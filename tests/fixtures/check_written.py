#!/usr/bin/env python3
"""Reads every nv_*.parquet parquet-nv wrote with pyarrow and compares it with the text beside it.

    oracle-venv/bin/python -I tests/fixtures/check_written.py

The `.expected` text is what parquet-nv's tests say the file holds (written by
`PQ_REGEN=1 novo test tests/written_tests.nv`); pyarrow's reading must print the same.
It also checks the footer pyarrow parsed: the codec and the encodings the file claims.
"""
import os
import sys

import pyarrow.parquet as pq

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_fixtures import expected  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
# What each fixture must report in its footer: (codec, an encoding that must appear in column 'label').
WANT = {
    'nv_six_uncompressed': ('UNCOMPRESSED', 'PLAIN'),
    'nv_six_gzip': ('GZIP', 'PLAIN'),
    'nv_six_zstd': ('ZSTD', 'PLAIN'),
    'nv_six_lz4_raw': ('LZ4', 'PLAIN'),  # pyarrow's name for LZ4_RAW
    'nv_six_dictionary': ('ZSTD', 'RLE_DICTIONARY'),
}


def main():
    bad = 0
    for name in sorted(f[:-len('.parquet')] for f in os.listdir(HERE) if f.startswith('nv_') and f.endswith('.parquet')):
        path = os.path.join(HERE, name + '.parquet')
        table = pq.read_table(path)
        want = open(os.path.join(HERE, name + '.expected')).read()
        got = expected(table)
        ok = got == want
        meta = pq.ParquetFile(path).metadata
        notes = ''
        if name in WANT:
            codec, enc = WANT[name]
            for rg in range(meta.num_row_groups):
                for c in range(meta.num_columns):
                    chunk = meta.row_group(rg).column(c)
                    if chunk.compression != codec:
                        ok = False
                        notes += ' codec %s != %s' % (chunk.compression, codec)
                    if chunk.path_in_schema == 'label' and enc not in chunk.encodings:
                        ok = False
                        notes += ' encodings %s lack %s' % (chunk.encodings, enc)
        print('%-26s %s%s' % (name, 'ok' if ok else 'DIFFERS', notes))
        if not ok:
            bad += 1
            for g, w in zip(got.split('\n'), want.split('\n')):
                if g != w:
                    print('   pyarrow:', g[:160])
                    print('   wanted :', w[:160])
                    break
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
