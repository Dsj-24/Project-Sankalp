"""Tests for NeuroformerV2 model — forward pass and shape checks."""

import torch
import pytest

from sankalp.ml.neuroformer import NeuroformerV2, PositionalEncoding


class TestPositionalEncoding:
    def test_output_shape(self):
        pe = PositionalEncoding(d_model=64, max_len=32)
        x = torch.randn(4, 10, 64)
        out = pe(x)
        assert out.shape == (4, 10, 64)

    def test_single_timestep(self):
        pe = PositionalEncoding(d_model=128, max_len=64)
        x = torch.randn(2, 1, 128)
        out = pe(x)
        assert out.shape == (2, 1, 128)


class TestNeuroformerV2:
    def test_instantiation(self):
        model = NeuroformerV2(input_dim=10, n_classes=2)
        assert model is not None

    def test_forward_t1_2d_input(self):
        """T=1 baseline: (B, d_in) → (B, n_classes)."""
        model = NeuroformerV2(input_dim=12, d_model=64, n_classes=2)
        x = torch.randn(8, 12)
        out = model(x)
        assert out.shape == (8, 2)

    def test_forward_t1_3d_input(self):
        """T=1 with explicit unsqueeze: (B, 1, d_in) → (B, n_classes)."""
        model = NeuroformerV2(input_dim=12, d_model=64, n_classes=2)
        x = torch.randn(8, 1, 12)
        out = model(x)
        assert out.shape == (8, 2)

    def test_forward_t_gt_1(self):
        """T>1 temporal: (B, T, d_in) → (B, n_classes)."""
        model = NeuroformerV2(input_dim=10, d_model=64, n_classes=3)
        x = torch.randn(4, 5, 10)  # 5 timesteps
        out = model(x)
        assert out.shape == (4, 3)

    def test_softmax_probabilities(self):
        """Output probabilities should sum to ~1 after softmax."""
        model = NeuroformerV2(input_dim=8, d_model=32, n_classes=2)
        x = torch.randn(4, 8)
        with torch.no_grad():
            logits = model(x)
            probs = torch.softmax(logits, dim=1)
        sums = probs.sum(dim=1)
        for s in sums:
            assert abs(s.item() - 1.0) < 1e-5

    def test_different_input_dims(self):
        """Model handles various feature dimensionalities."""
        for d_in in [5, 10, 20, 50]:
            model = NeuroformerV2(input_dim=d_in, d_model=32, n_classes=2)
            x = torch.randn(2, d_in)
            out = model(x)
            assert out.shape == (2, 2)

    def test_with_mask(self):
        """T>1 with padding mask."""
        model = NeuroformerV2(input_dim=8, d_model=32, n_classes=2)
        x = torch.randn(4, 6, 8)
        # Mask: True means padded (ignored)
        mask = torch.zeros(4, 6, dtype=torch.bool)
        mask[:, 4:] = True  # Last 2 timesteps are padding
        out = model(x, mask=mask)
        assert out.shape == (4, 2)

    def test_single_sample(self):
        """Batch size = 1."""
        model = NeuroformerV2(input_dim=10, d_model=32, n_classes=2)
        x = torch.randn(1, 10)
        out = model(x)
        assert out.shape == (1, 2)
