//! akashic_auth_consttime_kernel.rs
//! #![no_std] Zero-Panic Constant-Time Auth & Exponential Backoff Kernel
//! Complexity:
//!   - ct_eq_bytes: O(N) time, O(1) stack space, zero early-exit branch on byte mismatch.
//!   - exponential_lockout_sec: O(1) time, O(1) space, saturating arithmetic.
//!   - fnv1a_64_chain: O(N) time, O(1) space.
//! Invariants: Zero heap allocation, zero panicking unwraps or expects, zero explicit panics, 100% safe Rust.

#![no_std]

/// Constant-time slice equality returning `true` iff `a.len() == b.len()` and all bytes match.
/// Time: O(N), Space: O(1).
pub fn ct_eq_bytes(a: &[u8], b: &[u8]) -> bool {
    if a.len() != b.len() {
        return false;
    }
    let mut diff: u8 = 0;
    let mut i: usize = 0;
    while i < a.len() {
        diff |= a[i] ^ b[i];
        i += 1;
    }
    diff == 0
}

/// Computes progressive brute-force lockout duration in seconds with saturation.
/// Time: O(1), Space: O(1).
pub const fn exponential_lockout_sec(failed_attempts: u32, max_attempts: u32, base_sec: u32) -> u32 {
    if failed_attempts < max_attempts {
        return 0;
    }
    let exp = failed_attempts - max_attempts;
    let clamped_exp = if exp > 6 { 6 } else { exp };
    base_sec.saturating_mul(1u32 << clamped_exp)
}

/// Deterministic 64-bit FNV-1a chaining helper for lightweight embedded audit framing.
/// Time: O(N), Space: O(1).
pub fn fnv1a_64_chain(seed: u64, data: &[u8]) -> u64 {
    let mut h: u64 = if seed == 0 { 0xcbf29ce484222325 } else { seed };
    let mut i: usize = 0;
    while i < data.len() {
        h ^= data[i] as u64;
        h = h.wrapping_mul(0x100000001b3);
        i += 1;
    }
    h
}
