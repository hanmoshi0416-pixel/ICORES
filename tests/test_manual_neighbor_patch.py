import hashlib
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('neighbor_installer', ROOT/'scripts/install_manual_neighbors_patch.py')
installer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(installer)


class NeighborPatchTests(unittest.TestCase):
    def prepare(self, directory):
        root=directory/'project'; stage=directory/'stage'
        root.mkdir(); (stage/'payload/src').mkdir(parents=True)
        (root/'src').mkdir(); (root/'src/example.py').write_bytes(b'old source\n')
        (root/'input.json').write_bytes(b'unchanged input\n')
        (stage/'payload/src/example.py').write_bytes(b'new source\n')
        (stage/'manifest.json').write_text(json.dumps({
            'required_inputs':{'input.json':hashlib.sha256(b'unchanged input\n').hexdigest()},
            'files':{'src/example.py':hashlib.sha256(b'new source\n').hexdigest()}}))
        return root,stage

    def test_installer_backs_up_sources_and_preserves_inputs(self):
        with tempfile.TemporaryDirectory() as directory:
            root,stage=self.prepare(Path(directory))
            installer.install(stage,root)
            self.assertEqual((root/'src/example.py').read_bytes(),b'new source\n')
            self.assertEqual((root/'input.json').read_bytes(),b'unchanged input\n')
            copies=list((root/'backups').glob('*/src/example.py'))
            self.assertEqual(len(copies),1)
            self.assertEqual(copies[0].read_bytes(),b'old source\n')

    def test_installer_refuses_mismatched_input_before_changes(self):
        with tempfile.TemporaryDirectory() as directory:
            root,stage=self.prepare(Path(directory))
            (root/'input.json').write_bytes(b'different input\n')
            with self.assertRaises(RuntimeError):
                installer.install(stage,root)
            self.assertEqual((root/'src/example.py').read_bytes(),b'old source\n')
            self.assertFalse((root/'backups').exists())

    def test_installer_rejects_parent_escape(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                installer.contained(Path(directory).resolve(),'../outside.py')

    def test_installer_optionally_synchronizes_repro_layout(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            root,stage=self.prepare(base)
            repro=base/'repro_fixed'
            (repro/'data').mkdir(parents=True)
            (repro/'data/layout.json').write_bytes(b'old layout\n')
            (stage/'external_payload/repro_fixed/data').mkdir(parents=True)
            payload=b'154-edge layout\n'
            (stage/'external_payload/repro_fixed/data/layout.json').write_bytes(payload)
            manifest=json.loads((stage/'manifest.json').read_text())
            manifest['external_files']={
                'data/layout.json':hashlib.sha256(payload).hexdigest()
            }
            (stage/'manifest.json').write_text(json.dumps(manifest))
            installer.install(stage,root,repro)
            self.assertEqual((repro/'data/layout.json').read_bytes(),payload)
            copies=list((root/'backups').glob('*/external_repro_fixed/data/layout.json'))
            self.assertEqual(len(copies),1)
            self.assertEqual(copies[0].read_bytes(),b'old layout\n')
