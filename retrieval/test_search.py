"""Small deterministic tests: python -m unittest discover -s retrieval."""
import unittest
import numpy as np
from search import maxsim, rank


class RetrievalTests(unittest.TestCase):
    def test_best_patch_per_token(self):
        queries = [np.array([[1, 0], [0, 1]]), np.array([[-1, 0]])]
        pages = [np.array([[1, 0], [0, 1]]), np.array([[0, -1]])]
        np.testing.assert_array_equal(maxsim(queries, pages), [[2, -1], [0, 0]])

    def test_duplicate_and_tie_order(self):
        pages = {'z': 'b', 'x': 'b', 'y': 'a'}
        self.assertEqual(rank(np.array([1., 1., 1.]), pages), [2, 1])
        self.assertEqual(rank(np.array([2., 1., 1.]), pages), [0, 2])
        with self.assertRaises(ValueError):
            rank(np.array([np.nan, 1., 1.]), pages)
