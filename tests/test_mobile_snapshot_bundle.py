from contextlib import closing
import gzip
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock

from mfds_mobile import ingredient_index as index


class SnapshotBundleTests(TestCase):
    def test_bundle_is_exact_mobile_database_opened_read_only(self):
        path = index.default_index_path()
        self.assertEqual(path.stat().st_size, index.SNAPSHOT_BYTES)
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), index.SNAPSHOT_SHA256)
        self.assertEqual(index.default_index_path(), path)
        with closing(index.open_index()) as database:
            metadata = dict(database.execute('SELECT key,value FROM metadata'))
            self.assertEqual(metadata['as_of'], '2026-12-07')
            self.assertEqual(metadata['indexed_products'], '33984')
            self.assertEqual(database.execute('PRAGMA query_only').fetchone()[0], 1)

    def test_bundle_rejects_a_truncated_or_different_database(self):
        with TemporaryDirectory() as directory:
            archive = Path(directory) / 'snapshot.sqlite3.gz'
            archive.write_bytes(gzip.compress(b'SQLite format 3\0'))
            with self.assertRaises(index.IndexUnavailable):
                index._unpack_snapshot(str(archive))
            archive.write_bytes(b'not a gzip')
            with self.assertRaises(index.IndexUnavailable):
                index._unpack_snapshot(str(archive))

    def test_explicit_missing_index_does_not_fall_back_to_bundle(self):
        with mock.patch.object(index, 'default_index_path') as bundled:
            with self.assertRaises(index.IndexUnavailable):
                index.open_index('/nonexistent/medilens-explicit.sqlite3')
        bundled.assert_not_called()
