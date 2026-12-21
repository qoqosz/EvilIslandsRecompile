# Save files of the original game

The format of the original game's saves, as far as it is known.
Tools: `tools/eisave/` (`codec.py` for the container and its LZ codec,
`tree.py` for the element trees).

## Original save slot

`<data>/evilislands/install/saves/<slot>/` (slots `save1..`, `saveq` quick,
`savea` auto at zone entry):

- `info.sav`: u32 0x111, u32 3, f32 game time, campaign id (`gipat\0`),
  zone id (`gz1g\0`), u32 save time, user name (`test1\0`, may be empty).
- `shot.sav`: 256x192 RGB565 thumbnail.
- `scenario.sav` (magic 0xDEAD): campaign state (hero, items, item tables,
  quests). Written by 0x57B3B0 (state gathered from 0x4A8560, 0x5F85C0,
  0x4A5250, 0x410C10 into a memory stream), read by 0x57ABA0.
- `mission.sav` (magic 0x102): the zone's live state, starting with
  `zone1.mob\0zone1.mpr\0gz1g\0`, then every object (units, torches,
  gates, sounds, ...). Only for zones of type 0 or 2 (zone table
  0x79BF00, `+0x28`); a save in a base zone has no mission.sav and the
  load goes to that zone's screen (0x57C460).

### Container (0x579B80 writes, 0x579830 reads)

    u32 magic, u32 version (0x74), u32 checksum, u8 compressed, data

- Checksum over the uncompressed data as u32 words:
  `h ^= w; h *= (h & 0xFC) | 3` (only for version > 0x6B).
- compressed = 1: LZ stream (below). The loader verifies the checksum.
- compressed = 0: data stored as is; the loader skips the checksum.
  The game writes this itself when its compressor's output does not
  round-trip. Verified: a save rewritten raw loads from the Load menu
  with its position, log and minimap intact.

### LZ stream (decoder 0x430960)

u32 uncompressed size, then items until that many bytes are out. Flags and
numbers come from an LSB-first bit buffer refilled one byte at a time from
the stream; a literal is the next whole byte of the stream itself. History
is a 1024-byte ring (`& 0x3FF`), copy source `pos - dist - 1`.

- flag 0: literal byte.
- flag 1: length, then distance, each a prefix code (`codec.py` `_length`,
  `_distance`; lengths 2..226, distances 0..0x1561).

### scenario.sav contents

Sections back to back, each a blob: u16 `size << 1`, or u32
`size << 1 | 1` above 30000 bytes (0x4A5250 writes, 0x4A51C0 reads).

1. Campaign (0x4A8560 / reader 0x4A8310): an element tree
   (`tree.py`; u8 tag, size as above, payload; chunk reader 0x409070,
   0x409EA0). Tag 2 lists objects by 32-bit id, each with a raw record:
   - five traders (Gipat, spells, Kania, Hadagan, Jun): stock lists of
     item and spell names;
   - the travelling party (zone id first, `gz1g`): the hero ("Human
     Hero", prototype `unhuma`), a raw dump of the game's unit structures
     (floats, counts, and heap/stack pointers mixed in).
2. Interface (0x5F85C0 / 0x5F8420): quest ids (`zt7`, `q0g`), the message
   log text with colour codes (0x07 'C' + RGB), ...
3. A blob from 0x7AFDF8, then the camera (0x410C10 on 0x79B2A8).
