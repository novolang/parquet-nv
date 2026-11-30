# Changelog

All notable changes to parquet-nv are recorded here. The format is
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this
package follows [Semantic Versioning](https://semver.org/spec/v2.0.0.html)
with the pre-1.0 rule that a breaking change bumps the MINOR number.

## 0.1.2 — 2026-11-30

### Fixed

- zstd-nv is taken at 0.1.2 or newer.  Its decoder kept its position behind after a raw or a run-length block, so a later block that matched into those bytes was refused as damaged or copied from the wrong place.  A page compressed by zstd 1.5.7 at its default level is read.

## 0.1.1 — 2026-11-29

### Changed

- A `FLOAT` page is written and read with `float.to_bits32` and `float.from_bits32`, and the smaller of two counts is `math.min`.  The private `narrow32`, `rounded`, `widen32` and `min_of` are gone, 55 lines.  No signature of the package changed.
- The toolchain floor is 0.26.3, the release that has these calls.

## 0.1.0 — 2026-10-29

The first release with bodies.  Every function declared in 0.0.x is implemented, and every one is checked against pyarrow 26.0.0 in both directions: files pyarrow wrote read back here, and files written here read back in pyarrow, across `UNCOMPRESSED`, `GZIP`, `ZSTD` and `LZ4_RAW`, both data page versions, and the `PLAIN`, dictionary, `DELTA_BINARY_PACKED`, `DELTA_LENGTH_BYTE_ARRAY`, `DELTA_BYTE_ARRAY`, `BYTE_STREAM_SPLIT` and `RLE` encodings.  The dependencies move to flate-nv `^0.1.1`, zstd-nv `^0.1.0` and lz4-nv `^0.1.0`; flate-nv 0.1.1 is the release that renames its private `Cursor` struct, so the package builds beside `std.bytes.Cursor`.  The package needs Novo 0.21.1 or later.

Breaking changes to the interface, each one made because a signature could not be implemented as it stood:

- `PqStats` gains a `body: Bytes` field.  The four bound spans index it, so a decoded footer's statistics outlive the footer and a writer's statistics have bytes to point at.
- `PqColumn` gains `repeated_at: [Int]`, the definition level at which an element of each repeated ancestor exists, which `levels_to_offsets` needs and the column did not record.
- `PqWriter` gains `current` and `current_open`, the chunk being built, whose offsets and sizes grow with each page.
- `PqReader` gains `phase`, `meta`, `queue`, `queue_rg` and `queue_path`, the state the request machine carries between `supply` calls.
- `PqEncoding` gains `PqRleDictionary` (code 8).  `effective_encoding(PqPlainDictionary, false)` answers it, as the documentation said it would answer RLE_DICTIONARY.
- `PqFault` gains `PqCodecFailed` (a codec refused its payload) and `PqArrowRefused` (arrow-nv refused an array).  `PqRangeMismatch` is an incomplete fault, not a corrupt one: asking again is the cure.
- `writable_codecs` includes `LZ4_RAW`, and `writable_encodings` is `PLAIN`, `RLE_DICTIONARY` and `RLE`.
- `stats_are_trustworthy` is false when no bound is present.

Added: `pqthrift.begin_struct`, `pqmeta.write_footer`, `.footer_size_bound`, `.codec_code`, `.read_stats`, `.write_stats_field`, `.with_bounds`, `.with_bounds_exact`, `.with_bounds_partial`, `pqcomp.decompress_with`, `.compress_with` (the configuration as an argument), `pqread.open_page`, `.page_payload`, `.empty_meta`, `pqlevel.levels_end`, `pqencode.run_values`, `pqmeta.w_i32_run`.

Read from real files: a chunk with no data page may carry data offset 0 beside a real dictionary offset, and an empty list may carry element type 0.

Limits: a decoded column is a flat column or a list of one level of repetition.  A struct or a map column, and a list inside a list, are refused with `PqEncodingUnsupported`; a leaf under an optional group is null wherever any ancestor is.  Snappy, Brotli, LZO and the older `LZ4` codec are named as unavailable unless the caller supplies a decompressor.

This release requires novo 0.23.0 or later.

## 0.0.5 — 2026-10-28

The dependency requirement is raised: `flate-nv` from ^0.0.2 to ^0.0.4, `zstd-nv` from ^0.0.1 to ^0.0.4, `lz4-nv` from ^0.0.1 to ^0.0.3.  The newest version of each builds with no migration warning under the 0.22.0 compiler, and the older one drew E2050, E2052 or E2055 warnings into this package's build.  No signature and no behaviour changed.

## 0.0.4 — 2026-10-25

A call that passes a variable to a `var` parameter now writes the `var` marker, which the 0.21.1 compiler asks for (E2050).  The package needs Novo 0.21.1 or later.  A file that names a sibling module's type, function or constant now has the `use` line for that module (E2033, E2003).  No signature and no behaviour changed.

## 0.0.3 — 2026-09-28

The dependency ranges move to the dependencies' current releases.  A
pre-1.0 caret range admits only the release it names, so the old
ranges held this package on interface releases, and a program could
not take this package beside those packages' current releases.  No
signature in this package changed.

- arrow-nv: `^0.0.1` to `^0.1.0`.

## 0.0.2 — 2026-09-15

README rewritten to the package README style guide (docs/writing-a-readme.md); no change to the interface.

## 0.0.1 — 2026-09-11

The **interface**: every signature and every effect row, and no bodies.
`stability = "draft"`, and the release is recorded `implemented = false`.

### Added

- `pqtype` — the six physical types, both annotation systems with a
  stated precedence, and the flattening that turns a schema tree into
  the column chunks a row group carries.
- `pqthrift` — the Thrift compact subset, with the field-id delta state
  in a value because a free function could not carry it.
- `pqmeta` — the footer, the page index, and statistics as a producer's
  claim with `stats_are_trustworthy` beside them.
- `pqlevel` — definition and repetition levels, `record_starts`, and
  the two streams that are absent rather than empty at level zero.
- `pqencode` — seven encodings read, three named writable, and the two
  framings `RLE` has.
- `pqpage` — the two page versions and what they differ in, with a v2
  page's own `is_compressed` flag.
- `pqcomp` — `GZIP`, `ZSTD` and `LZ4_RAW` run; `SNAPPY`, `BROTLI`,
  `LZO` and the deprecated `LZ4` named; `PqDecompressor` for a caller
  that has one.
- `pqread` — the request machine, `PqSource[e]`, and the range
  arithmetic a host can plan with before driving it.
- `pqwrite` — pages, chunks, row groups and a footer into a cursor the
  caller sized, with every writer choice named.
- `pqarrow` — the bridge, with `levels_to_offsets` published separately
  because it is where a nested conversion is right or wrong.
- `pqfault` — every refusal, naming a row group, a column path, a page
  and a byte, classified incomplete / corrupt / unavailable.

### Known

- **`PqRequest` is the load-bearing interface.** A Parquet file is not
  a stream; a feed-and-drain reader would read all of it and throw the
  format's value away. The core asks, the host performs.
- **A record boundary is a repetition level of zero** and nothing else
  marks one.
- **Statistics are a claim**, so every predicate is `may_contain` and
  missing statistics answer true.
- **Snappy is the format's default and has no package on the registry.**
  A `snappy-nv` row is this package's largest gap; `PqDecompressor` is
  the interim.
- **`RLE`, `PLAIN_DICTIONARY` and `LZ4` each name two things**, and all
  three are handled by name rather than by guess.
- **A writer emits v1 pages, three encodings and ZSTD**, each choice
  argued in the README.
- **No `@tier(embedded)` claim.** A footer is a tree of boxed structs.
- A sibling path dependency on arrow-nv while both are staged; it
  becomes `^0.0.1` before the first publish.
