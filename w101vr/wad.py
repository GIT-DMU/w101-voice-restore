"""Reading and patching KingsIsle KIWAD archives.

Layout: b"KIWAD", u32 version, u32 count, [u8 flags if version >= 2], then per entry
u32 offset, u32 size, u32 compressed_size, u8 is_compressed, u32 crc, u32 name_length, name (NUL-terminated).
The CRC is a CRC-32 without the final inversion: zlib.crc32(data, 0xFFFFFFFF) ^ 0xFFFFFFFF.
"""
import hashlib
import struct
import zlib

ENTRY_FIXED = 21  # offset, size, zsize, comp, crc, name_length


def kcrc(data):
    return zlib.crc32(data, 0xFFFFFFFF) ^ 0xFFFFFFFF


def norm(name):
    return name.decode('utf-8', errors='replace').rstrip('\x00')


def stored_length(e):
    return e['zs'] if e['comp'] else e['size']


def read_index(path):
    """Return (entries, sha1 of the index). Only the header is read."""
    with open(path, 'rb') as f:
        head = f.read(13)
        if head[:5] != b'KIWAD':
            raise ValueError(f'{path}: not a KIWAD archive')
        version, count = struct.unpack('<II', head[5:13])
        extra = f.read(1) if version >= 2 else b''
        digest = hashlib.sha1(head + extra)
        entries = []
        for _ in range(count):
            hpos = f.tell()
            fixed = f.read(ENTRY_FIXED)
            digest.update(fixed)
            off, size, zs = struct.unpack('<III', fixed[:12])
            crc, name_len = struct.unpack('<II', fixed[13:21])
            name = f.read(name_len)
            digest.update(name)
            entries.append(dict(name=name, off=off, size=size, zs=zs, comp=fixed[12], crc=crc, hpos=hpos))
    return entries, digest.hexdigest()


def read_entry(path, e):
    with open(path, 'rb') as f:
        f.seek(e['off'])
        return f.read(stored_length(e))


def is_complete(path):
    """True if every entry holds data with a valid CRC (i.e. nothing is still to be streamed)."""
    entries, _ = read_index(path)
    with open(path, 'rb') as f:
        for e in entries:
            f.seek(e['off'])
            if kcrc(f.read(stored_length(e))) != e['crc']:
                return False
    return True


def append_replace(path, replacements):
    """Patch a WAD in place: append new data and point the given entries at it.

    `replacements` maps an entry (from read_index of this file) to (data, size, zsize, comp) of the new content.
    All other entries keep their offsets byte for byte, so the game keeps streaming them as usual.
    Returns the list of (old_offset, new_offset, stored_len, crc) for .utd bookkeeping.
    """
    moved = []
    with open(path, 'r+b') as f:
        for e, (data, size, zs, comp) in replacements:
            new_off = f.seek(0, 2)
            f.write(data)
            crc = kcrc(data)
            f.seek(e['hpos'])
            f.write(struct.pack('<III', new_off, size, zs if comp else 0xFFFFFFFF) + bytes([comp]) + struct.pack('<I', crc))
            moved.append((e['off'], new_off, len(data), crc))
    return moved


def read_utd(path):
    """.utd = list of 16-byte records (0, offset, length, crc) of entries already streamed into the WAD."""
    with open(path, 'rb') as f:
        raw = f.read()
    return [struct.unpack('<IIII', raw[i:i + 16]) for i in range(0, len(raw) - 15, 16)]


def write_utd(path, records):
    with open(path, 'wb') as f:
        for r in records:
            f.write(struct.pack('<IIII', *r))
