//! A made-up ITC capture (2.4 MS/s, cu8, centre 221.05 MHz) to test without a radio: a region whose radio
//! IDs start with other bytes than the known ones, partly on a channel outside fredd's default list.
//! All IDs, addresses and positions are invented.
//! Usage: `cargo run --release -p fredhub-core --example itc_synth OUT.cu8 [rounds]`
use fredhub_core::iq::C32;
use fredhub_core::itc::link::channel_hz;
use fredhub_core::itc::wideband::upsampler;
use fredhub_core::itc::{modulate, packet_bits, Mode};
use std::io::Write;

const RATE: f64 = 2_400_000.0;
const CENTER: f64 = 221_050_000.0;

fn beacon(id: [u8; 3]) -> Vec<u8> {
    let mut p = vec![0x88, id[0], id[1], id[2]];
    p.extend(27_300_000i32.to_be_bytes()); // 45.5
    p.extend((-60_150_000i32).to_be_bytes()); // -100.25
    p.extend([150, 1, 5, 0x08, 150, 0, 0, 0, 0]);
    p
}

/// A road number message; `from_base`: the tower sends it.
fn unicast(base: [u8; 3], loco: [u8; 3], number: &str, from_base: bool) -> Vec<u8> {
    let (src, dst) = if from_base {
        (base, loco)
    } else {
        (loco, base)
    };
    let mut p = [src, dst].concat();
    p.extend([1, 1, 40]);
    p.extend(format!("l.xy.xy+{number}\0b.xy.app\0").bytes());
    p
}

fn wayside(address: u64, status: &[u8]) -> Vec<u8> {
    let mut p = address.to_be_bytes()[3..].to_vec();
    p.extend([0x8c, 0x57, 1]);
    p.extend(status);
    p.extend([0xde, 0xad, 0xbe, 0xef]); // stands in for the HMAC
    p
}

fn main() {
    let mut args = std::env::args().skip(1);
    let path = args.next().expect("usage: itc_synth OUT.cu8 [rounds]");
    let rounds: usize = args.next().and_then(|s| s.parse().ok()).unwrap_or(3);
    let base = [0x38, 0x00, 0x01];
    let mut long = unicast(base, [0x39, 0x00, 0x2a], "1234", true);
    long.resize(120, 0x5a);
    let packets: Vec<(u32, Mode, u8, Vec<u8>)> = vec![
        (102, Mode::HR, 0x02, beacon(base)),
        (102, Mode::HR, 0x02, beacon([0x38, 0x00, 0x02])),
        (
            150,
            Mode::HR,
            0x70,
            unicast(base, [0x39, 0x00, 0x2a], "1234", true),
        ),
        (
            150,
            Mode::HR,
            0x70,
            unicast(base, [0x39, 0x00, 0x2b], "5678", false),
        ),
        (150, Mode::HR, 0x33, wayside(799_999_901_203, &[0x7b, 0xc0])),
        (150, Mode::FR, 0x34, wayside(799_999_901_303, &[0x18, 0xc0])),
        // more than 71 bytes, and a multiple of 12 bytes (60 with the CRC): fredd before 0.40.0 decodes neither
        (150, Mode::HR, 0x70, long),
        (102, Mode::HR, 0x07, vec![0x5a; 58]),
    ];
    let mut f = std::io::BufWriter::new(std::fs::File::create(&path).unwrap());
    let mut seed: u32 = 1;
    let mut noise = || {
        seed ^= seed << 13;
        seed ^= seed >> 17;
        seed ^= seed << 5;
        (seed as f32 / u32::MAX as f32 - 0.5) * 3.0
    };
    let mut n = 0u64;
    let mut write = |iq: &[C32], offset: f64, n: &mut u64| {
        for s in iq {
            let w = std::f64::consts::TAU * (offset * *n as f64 / RATE).fract();
            let (sn, c) = (w.sin() as f32, w.cos() as f32);
            let (re, im) = (s.re * c - s.im * sn, s.re * sn + s.im * c);
            let q = |x: f32, d: f32| (127.5 + 60.0 * x + d).round().clamp(0.0, 255.0) as u8;
            f.write_all(&[q(re, noise()), q(im, noise())]).unwrap();
            *n += 1;
        }
    };
    let quiet = vec![C32::default(); (0.7 * RATE) as usize];
    write(&vec![C32::default(); (3.0 * RATE) as usize], 0.0, &mut n); // the gate learns the floor
    for _ in 0..rounds {
        for (ch, mode, ty, payload) in &packets {
            let mut x = modulate(&packet_bits(*ty, payload), *mode, 0.0);
            for mut stage in upsampler(RATE) {
                let mut y = Vec::new();
                stage.process(&x, &mut y);
                x = y;
            }
            write(&x, channel_hz(*ch) as f64 - CENTER, &mut n);
            write(&quiet, 0.0, &mut n);
        }
    }
    println!(
        "{path}: {:.1} s, {} packets",
        n as f64 / RATE,
        rounds * packets.len()
    );
}
