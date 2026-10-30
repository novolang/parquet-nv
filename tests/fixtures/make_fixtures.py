#!/usr/bin/env python3
"""Writes the pyarrow-made fixtures parquet-nv reads, and the text each one must decode to.

    oracle-venv/bin/python -I tests/fixtures/make_fixtures.py

For each fixture `py_<name>.parquet` it writes `py_<name>.expected`: one line per column,
`<name>=<cell>,<cell>,...`.  A cell is the value in a form both sides can print exactly:
integers and temporal values as decimal integers (a timestamp or date is its stored integer),
a float as the signed 64-bit pattern of its binary64 value, a boolean as 0 or 1, text and
binary as lower-case hex of the bytes, a decimal as the hex of its 16 little-endian bytes of
unscaled value, a list as `[cell;cell]`, and a null as `null`.
"""
import datetime
import decimal
import os
import struct
import sys

import pyarrow as pa
import pyarrow.parquet as pq

HERE = os.path.dirname(os.path.abspath(__file__))


def float_bits(v):
    return str(struct.unpack('<q', struct.pack('<d', v))[0])


def cell(typ, v):
    if v is None:
        return 'null'
    if pa.types.is_list(typ):
        return '[' + ';'.join(cell(typ.value_type, x) for x in v) + ']'
    if pa.types.is_floating(typ):
        return float_bits(v)
    if pa.types.is_boolean(typ):
        return '1' if v else '0'
    if pa.types.is_string(typ):
        return v.encode().hex()
    if pa.types.is_binary(typ) or pa.types.is_fixed_size_binary(typ):
        return bytes(v).hex()
    if pa.types.is_decimal(typ):
        unscaled = int(v.scaleb(typ.scale))
        return unscaled.to_bytes(16, 'little', signed=True).hex()
    if pa.types.is_timestamp(typ):
        return str(int(pa.scalar(v, typ).cast(pa.int64()).as_py()))
    if pa.types.is_date32(typ):
        return str((v - datetime.date(1970, 1, 1)).days)
    if pa.types.is_time64(typ):
        return str(((v.hour * 60 + v.minute) * 60 + v.second) * 1000000 + v.microsecond)
    return str(v)


def expected(table):
    lines = []
    for name in table.column_names:
        col = table.column(name)
        lines.append(name + '=' + ','.join(cell(col.type, v) for v in col.to_pylist()))
    return '\n'.join(lines) + '\n'


def flat(n=23):
    d = decimal.Decimal
    return pa.table({
        'i32': pa.array([None if i % 5 == 3 else i * 1000003 - 7 for i in range(n)], pa.int32()),
        'i64': pa.array([i * 4000000007 - 5 for i in range(n)], pa.int64()),
        'f32': pa.array([None if i % 7 == 2 else i * 1.5 - 3.25 for i in range(n)], pa.float32()),
        'f64': pa.array([i / 3.0 for i in range(n)], pa.float64()),
        'flag': pa.array([None if i % 6 == 5 else i % 3 == 0 for i in range(n)], pa.bool_()),
        'name': pa.array([None if i % 4 == 1 else 'row-%d-é' % (i % 5) for i in range(n)], pa.string()),
        'blob': pa.array([bytes([i, 255 - i, 0, 7]) * (i % 3) for i in range(n)], pa.binary()),
        'fix': pa.array([bytes([i, i + 1, i + 2, i + 3]) for i in range(n)], pa.binary(4)),
        'day': pa.array([datetime.date(2020, 1, 1) + datetime.timedelta(days=i * 37) for i in range(n)], pa.date32()),
        'ts_utc': pa.array([datetime.datetime(2021, 5, 4, 3, 2, 1, i, tzinfo=datetime.timezone.utc) for i in range(n)],
                           pa.timestamp('us', tz='UTC')),
        'ts_wall': pa.array([datetime.datetime(1999, 12, 31, 23, 59, 59, i * 1000) for i in range(n)], pa.timestamp('ms')),
        'clock': pa.array([datetime.time(i % 24, i % 60, i % 60, i) for i in range(n)], pa.time64('us')),
        'price': pa.array([None if i % 9 == 4 else d(i * 12345 - 99999).scaleb(-2) for i in range(n)], pa.decimal128(10, 2)),
        'u8': pa.array([i * 11 % 256 for i in range(n)], pa.uint8()),
        'i16': pa.array([i * 1000 - 9000 for i in range(n)], pa.int16()),
        'u64': pa.array([i * 7 for i in range(n)], pa.uint64()),
    })


def lists(n=17):
    return pa.table({
        'tags': pa.array([None if i % 6 == 0 else ([] if i % 6 == 1 else [i * 2 + j for j in range(i % 4 + 1)])
                          for i in range(n)], pa.list_(pa.int64())),
        'words': pa.array([None if i % 5 == 0 else ([] if i % 5 == 1 else
                           [None if j == 1 else 'w%d' % (i + j) for j in range(i % 3 + 1)]) for i in range(n)],
                          pa.list_(pa.string())),
        'plain': pa.array(list(range(n)), pa.int32()),
    })


def many(n=300):
    return pa.table({
        'seq': pa.array(range(n), pa.int64()),
        'cat': pa.array(['alpha', 'beta', 'gamma', 'delta'][i % 4] * (1 + i % 3) for i in range(n)) if False else
        pa.array([['alpha', 'beta', 'gamma', 'delta'][i % 4] * (1 + i % 3) for i in range(n)], pa.string()),
        'wave': pa.array([((i * 37) % 101) / 8.0 for i in range(n)], pa.float64()),
    })


def write(name, table, **kw):
    path = os.path.join(HERE, 'py_%s.parquet' % name)
    pq.write_table(table, path, **kw)
    with open(path[:-len('.parquet')] + '.expected', 'w') as f:
        f.write(expected(table))
    print('%-28s %6d bytes' % (name, os.path.getsize(path)))


def main():
    for old in os.listdir(HERE):
        if old.startswith('py_'):
            os.remove(os.path.join(HERE, old))
    t = flat()
    # Every codec the interface names.  Brotli and snappy are written to prove they are refused by name.
    for codec in ['NONE', 'GZIP', 'ZSTD', 'LZ4', 'SNAPPY', 'BROTLI']:
        write('flat_%s' % codec.lower(), t, compression=codec, use_dictionary=False)
    # Both data page versions, with and without dictionaries.
    write('flat_v2_zstd', t, compression='ZSTD', data_page_version='2.0', use_dictionary=False)
    write('flat_v2_dict', t, compression='NONE', data_page_version='2.0', use_dictionary=True)
    write('flat_v1_dict', t, compression='GZIP', data_page_version='1.0', use_dictionary=True)
    # Every value encoding.
    write('enc_delta', t.select(['i32', 'i64', 'u8', 'i16', 'u64', 'day', 'ts_utc']), compression='NONE',
          use_dictionary=False, column_encoding={'i32': 'DELTA_BINARY_PACKED', 'i64': 'DELTA_BINARY_PACKED',
                                                  'u8': 'DELTA_BINARY_PACKED', 'i16': 'DELTA_BINARY_PACKED',
                                                  'u64': 'DELTA_BINARY_PACKED', 'day': 'DELTA_BINARY_PACKED',
                                                  'ts_utc': 'DELTA_BINARY_PACKED'})
    write('enc_delta_text', t.select(['name', 'blob']), compression='ZSTD', use_dictionary=False,
          column_encoding={'name': 'DELTA_BYTE_ARRAY', 'blob': 'DELTA_LENGTH_BYTE_ARRAY'})
    write('enc_delta_text2', t.select(['name', 'blob']), compression='NONE', use_dictionary=False,
          column_encoding={'name': 'DELTA_LENGTH_BYTE_ARRAY', 'blob': 'DELTA_BYTE_ARRAY'})
    write('enc_split', t.select(['f32', 'f64', 'i32', 'i64', 'fix']), compression='ZSTD', use_dictionary=False,
          column_encoding={'f32': 'BYTE_STREAM_SPLIT', 'f64': 'BYTE_STREAM_SPLIT', 'i32': 'BYTE_STREAM_SPLIT',
                           'i64': 'BYTE_STREAM_SPLIT', 'fix': 'BYTE_STREAM_SPLIT'})
    write('enc_rle_bool', t.select(['flag']), compression='NONE', data_page_version='2.0', use_dictionary=False,
          column_encoding={'flag': 'RLE'})
    # Nested lists, flat beside them, in one and in several pages.
    write('lists_v1', lists(), compression='NONE')
    write('lists_v2_zstd', lists(), compression='ZSTD', data_page_version='2.0')
    write('lists_pages', lists(), compression='GZIP', data_page_size=64, use_dictionary=False)
    # Many row groups and pages, with the page index.
    write('many_groups', many(), compression='ZSTD', row_group_size=120, data_page_size=256, write_page_index=True)
    write('many_dict_pages', many(), compression='NONE', row_group_size=300, data_page_size=128, use_dictionary=True)
    # The deprecated INT96 timestamp.
    ts = pa.table({'t': pa.array([datetime.datetime(2001, 2, 3, 4, 5, 6, 7 + i, tzinfo=None)
                                  for i in range(9)], pa.timestamp('ns'))})
    write('int96', ts, use_deprecated_int96_timestamps=True, compression='NONE')
    # An all-null column and an empty file.
    write('nulls', pa.table({'a': pa.array([None] * 5, pa.int32()), 'b': pa.array([None] * 5, pa.string())}), compression='NONE')
    write('empty', pa.table({'a': pa.array([], pa.int64())}), compression='NONE')
    # A struct and a map: valid Parquet this reader names as unsupported.
    write('struct', pa.table({'s': pa.array([{'x': 1, 'y': 'a'}, None, {'x': 3, 'y': None}])}), compression='NONE')
    write('map', pa.table({'m': pa.array([[('k', 1)], None], pa.map_(pa.string(), pa.int32()))}), compression='NONE')
    # Statistics: bounds the reader prunes with.
    write('stats', pa.table({'v': pa.array(list(range(100, 140)), pa.int64()),
                             's': pa.array(['b%03d' % i for i in range(40)], pa.string())}),
          compression='NONE', write_statistics=True, row_group_size=20, use_dictionary=False)


if __name__ == '__main__':
    sys.exit(main())
