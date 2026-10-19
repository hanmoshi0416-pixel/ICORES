import unittest
from types import SimpleNamespace
from unittest.mock import patch
from mf_hflp.io import load_hammerfest_instance
from mf_hflp.cli import build_parser, _load_run_inputs


class ManualNeighborTests(unittest.TestCase):
    def test_direct_manual_does_not_expand_to_two_hops(self):
        strict = load_hammerfest_instance(neighbor_mode="paper_manual")
        legacy = load_hammerfest_instance(neighbor_mode="layout_neighbors")
        self.assertEqual(strict.neighbors[27],[28,30,32,33])
        self.assertNotIn(34,strict.neighbors[27])
        self.assertIn(34,legacy.neighbors[27])
        self.assertNotIn(49, strict.neighbors[34])
        self.assertIn(50, strict.neighbors[45])
        self.assertNotIn(81, strict.neighbors[79])
        self.assertIn(6, strict.neighbors[5])
        self.assertIn(67, strict.neighbors[58])
        for i, ns in strict.neighbors.items():
            for j in ns:
                self.assertIn(i,strict.neighbors[j])
                self.assertEqual(strict.floor_of[i],strict.floor_of[j])
        self.assertEqual(strict.neighborhood_metadata['edge_count'],154)
        self.assertEqual(
            strict.neighborhood_metadata['adjacency_sha256'],
            'b92f152d61125c52f00bec810a09130391aa15e5b02491420ef8b891e6e876e4',
        )
        policy=strict.neighborhood_metadata['addition_policy']
        self.assertFalse(policy['automatic_additions'])
        self.assertEqual(policy['maximum_added_locations_per_center'],2)

    def test_cli_accepts_explicit_manual_graph(self):
        args=build_parser().parse_args(['solve','--model','M2','--full-instance','--neighbor-mode','paper_manual'])
        self.assertEqual(args.neighbor_mode,'paper_manual')

    def test_full_cli_defaults_to_manual_but_allows_legacy_reproduction(self):
        args=SimpleNamespace(full_instance=True, flow_matrices='unused.npz', top_q=None,
                             apply_locks=True, network=None, neighbor_mode=None)
        with patch('mf_hflp.cli.FlowMatrices.load'), patch('mf_hflp.cli.load_hammerfest_instance') as loader:
            _load_run_inputs(args, {'r_instance':{'area_increase_pct':8.0}})
            self.assertEqual(loader.call_args.kwargs['neighbor_mode'],'paper_manual')
            args.neighbor_mode='layout_neighbors'
            _load_run_inputs(args, {'r_instance':{'area_increase_pct':8.0}})
            self.assertEqual(loader.call_args.kwargs['neighbor_mode'],'layout_neighbors')


if __name__=='__main__':
    unittest.main()
