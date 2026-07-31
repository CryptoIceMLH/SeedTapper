# SeedTapper Plate Size Guide

## Supported Plate Sizes

SeedTapper supports 5 square plate sizes. The plate size can be selected in Settings or via the preset buttons.

| Plate | Engravable Area | QR Module Size (21x21) | Best For |
|-------|----------------|----------------------|----------|
| **41.5mm** | 37.5mm | 1.79mm | Compact single seed (12 words) |
| **56mm** | 52mm | 2.48mm | Standard single seed (12 or 24 words) |
| **66mm** | 62mm | 2.95mm | Single seed with large text |
| **85mm** | 81mm | 3.86mm | Multisig with descriptor + words |
| **100mm** | 96mm | 4.57mm | Multisig with maximum QR size |

**Engravable area** = plate size minus 2mm margin on each side.

**QR module size** = size of each QR square. Larger modules scan more reliably.

---

## What Gets Engraved Where

### Front Side
- **SeedQR code** fills the full engravable area on all plate sizes

### Back Side
- **Fingerprint** (FP: XXXXXXXX)
- **Notes** (user-entered text)
- **QR format info** (e.g. "21x21 CompactSeedQR - 12 words")
- **Seed words** (if enabled)
- **Descriptor QR** (multisig only)

---

## Single Seed Layouts

### 12-Word Seed

All plate sizes use **2 columns, 6 rows**. Font scales up with plate size.

| Plate | Word Layout | Font Size |
|-------|------------|-----------|
| 41.5mm | 2 columns, 6 rows | Small but readable |
| 56mm | 2 columns, 6 rows | Medium |
| 66mm | 2 columns, 6 rows | Large |
| 85mm | 2 columns, 6 rows | Very large |
| 100mm | 2 columns, 6 rows | Maximum |

### 24-Word Seed

Larger plates use 3 columns to keep rows manageable.

| Plate | Word Layout | Notes |
|-------|------------|-------|
| 41.5mm | 2 columns, 12 rows | Tight fit - warning shown |
| 56mm | 3 columns, 8 rows | Good balance |
| 66mm | 3 columns, 8 rows | Comfortable |
| 85mm | 3 columns, 8 rows | Spacious |
| 100mm | 3 columns, 8 rows | Very spacious |

---

## Multisig Layouts

Multisig engraving includes a **wallet descriptor QR code** on the back side. This QR is critical for wallet recovery - it must be large enough to scan reliably.

### Descriptor QR Only (no words on back)

| Plate | Allowed? | Descriptor QR Size |
|-------|----------|-------------------|
| 41.5mm | **BLOCKED** | Too small for reliable scan |
| 56mm | Yes | ~44mm |
| 66mm | Yes | ~54mm |
| 85mm | Yes | ~73mm |
| 100mm | Yes | ~88mm |

**Minimum plate: 56mm**

### Descriptor QR + Seed Words

The descriptor QR is maximized. Words are displayed in a single column beside it.

| Plate | Allowed? | Descriptor QR | Words |
|-------|----------|--------------|-------|
| 41.5mm | **BLOCKED** | - | - |
| 56mm | **BLOCKED** | - | - |
| 66mm | **BLOCKED** | - | - |
| 85mm | Yes | ~67mm | Single column, 12mm wide |
| 100mm | Yes | ~82mm | Single column, 12mm wide |

**Minimum plate: 85mm** - The descriptor QR must be large enough for reliable scanning. Smaller plates do not have enough space for both the descriptor QR and readable words.

---

## Recommendations

| Use Case | Recommended Plate |
|----------|------------------|
| Single seed, 12 words | **56mm** (standard) or **41.5mm** (compact) |
| Single seed, 24 words | **56mm** or larger |
| Multisig, descriptor only | **56mm** or larger |
| Multisig, descriptor + words | **85mm** or **100mm** |

---

## Why Some Combinations Are Blocked

- **Multisig descriptor on 41.5mm**: The descriptor QR would only be ~30mm, which is too small for reliable scanning with most QR readers
- **Multisig descriptor + words on plates < 85mm**: The descriptor QR would need to shrink too much to fit words beside it, compromising scan reliability. The descriptor QR is the only way to recover a multisig wallet configuration - it cannot be allowed to fail
