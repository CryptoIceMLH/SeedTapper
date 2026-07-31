"""
Wallet fingerprint derivation from BIP39 seed words.
Uses embit library (same as SeedSigner).

BIP39 mnemonic -> PBKDF2 seed bytes -> BIP32 master key (HMAC-SHA512)
-> master pubkey (secp256k1) -> Hash160 -> first 4 bytes = fingerprint

v2.0a: Pure-Python PBKDF2 fallback when hashlib.pbkdf2_hmac unavailable
       (buildroot Python without OpenSSL).
"""

import hashlib
import hmac


def _pbkdf2_hmac_sha512(password, salt, iterations, dklen=64):
    """
    Pure-Python PBKDF2-HMAC-SHA512.
    Fallback for when hashlib.pbkdf2_hmac is unavailable (no OpenSSL).
    BIP39 uses: password=mnemonic, salt=b"mnemonic"+passphrase, iterations=2048, dklen=64
    """
    hash_len = 64  # SHA-512 output length
    blocks_needed = (dklen + hash_len - 1) // hash_len
    dk = b""

    for block_num in range(1, blocks_needed + 1):
        # U1 = PRF(password, salt || INT_32_BE(block_num))
        u = hmac.new(password, salt + block_num.to_bytes(4, 'big'), hashlib.sha512).digest()
        result = u
        for _ in range(iterations - 1):
            u = hmac.new(password, u, hashlib.sha512).digest()
            result = bytes(a ^ b for a, b in zip(result, u))
        dk += result

    return dk[:dklen]


def _mnemonic_to_seed_fallback(mnemonic, passphrase=""):
    """
    BIP39 mnemonic to 64-byte seed using pure-Python PBKDF2.
    Used when embit's bip39.mnemonic_to_seed fails due to missing hashlib.pbkdf2_hmac.
    """
    password = mnemonic.encode("utf-8")
    salt = ("mnemonic" + passphrase).encode("utf-8")
    return _pbkdf2_hmac_sha512(password, salt, 2048, 64)


def get_fingerprint(words):
    """
    Derive wallet fingerprint from BIP39 seed words.

    Args:
        words: list of 12 or 24 BIP39 words

    Returns:
        str: 8-character hex fingerprint (e.g. "7A3B2C1D")
        None if derivation fails
    """
    try:
        from embit import bip39, bip32
        mnemonic = " ".join(words)

        # Try embit's native mnemonic_to_seed first (uses hashlib.pbkdf2_hmac)
        try:
            seed = bip39.mnemonic_to_seed(mnemonic)
        except AttributeError:
            # hashlib.pbkdf2_hmac missing — use pure-Python fallback
            seed = _mnemonic_to_seed_fallback(mnemonic)

        root = bip32.HDKey.from_seed(seed)
        return root.my_fingerprint.hex().upper()
    except ImportError:
        return None
    except Exception:
        return None
