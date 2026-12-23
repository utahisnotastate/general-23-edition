//! omnifill_bm25_conformal_kernel.rs
//! #![no_std] Zero-Panic Context Ranking & Multi-Objective Input Utility Kernel
//! Complexity:
//!   - bm25_tf_component: O(1) time, O(1) space
//!   - utility_score_fixed: O(1) time, O(1) space (fixed-point 0..=10000 basis points)
//!   - argmax_candidate: O(N) time, O(1) space
//! Invariants: Zero heap allocation, zero panicking unwraps or expects, zero explicit panics, 100% safe Rust.

#![no_std]

/// Computes normalized BM25 term-frequency saturation weight in basis points (0..=10000).
/// Time: O(1), Space: O(1).
pub const fn bm25_tf_bps(tf: u32, doc_len: u32, avg_len: u32) -> u32 {
    if tf == 0 || doc_len == 0 || avg_len == 0 {
        return 0;
    }
    // k1 = 1.5 (1500/1000), b = 0.75 (750/1000) in integer arithmetic
    let num = tf.saturating_mul(2500);
    let len_norm = 250u32.saturating_add(750u32.saturating_mul(doc_len) / avg_len);
    let denom = tf.saturating_mul(1000).saturating_add(1500u32.saturating_mul(len_norm) / 1000);
    if denom == 0 {
        return 0;
    }
    let scaled = num.saturating_mul(10000) / denom;
    if scaled > 10000 { 10000 } else { scaled }
}

/// Computes weighted candidate input utility in basis points (0..=10000).
/// Weights: specificity 30%, grounding 35%, schema_compliance 20%, recency 15%.
/// Time: O(1), Space: O(1).
pub const fn utility_score_bps(specificity_bps: u32, grounding_bps: u32, schema_bps: u32, recency_bps: u32) -> u32 {
    let s = specificity_bps.saturating_mul(30)
        .saturating_add(grounding_bps.saturating_mul(35))
        .saturating_add(schema_bps.saturating_mul(20))
        .saturating_add(recency_bps.saturating_mul(15)) / 100;
    if s > 10000 { 10000 } else { s }
}

/// Selects the highest-scoring candidate index deterministically without panicking.
/// Time: O(N), Space: O(1).
pub fn argmax_candidate(scores: &[u32]) -> Option<usize> {
    if scores.is_empty() {
        return None;
    }
    let mut best_idx: usize = 0;
    let mut best_val: u32 = scores[0];
    let mut i: usize = 1;
    while i < scores.len() {
        if scores[i] > best_val {
            best_val = scores[i];
            best_idx = i;
        }
        i += 1;
    }
    Some(best_idx)
}
