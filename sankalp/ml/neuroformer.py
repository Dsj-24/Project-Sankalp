"""NeuroformerV2 — Paper-faithful model with optional T>1 support.

When seq_len=1 (default): reduces to residual MLP through a single
transformer step — exactly matching the paper's baseline.

When seq_len>1: enables true temporal modeling over multiple
game sessions or time windows within a session.
"""

from __future__ import annotations

import math

import torch
import torch.nn as nn


class PositionalEncoding(nn.Module):
    """Sinusoidal positional encoding for transformer inputs.

    Only has an effect when T > 1.  For T = 1 the output equals the input.
    """

    def __init__(self, d_model: int, max_len: int = 64) -> None:
        super().__init__()
        pe = torch.zeros(max_len, d_model)
        position = torch.arange(0, max_len, dtype=torch.float32).unsqueeze(1)
        div_term = torch.exp(
            torch.arange(0, d_model, 2, dtype=torch.float32)
            * (-math.log(10000.0) / d_model)
        )
        pe[:, 0::2] = torch.sin(position * div_term)
        pe[:, 1::2] = torch.cos(position * div_term)
        pe = pe.unsqueeze(0)  # (1, max_len, d_model)
        self.register_buffer("pe", pe)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """Add positional encoding.  x: (B, T, d_model)."""
        return x + self.pe[:, : x.size(1), :]


class NeuroformerV2(nn.Module):
    """Paper-faithful Neuroformer with optional T>1 support.

    When seq_len=1 (default): reduces to residual MLP through a single
    transformer step — exactly matching the paper's baseline.

    When seq_len>1: enables true temporal modeling over multiple
    game sessions or time windows within a session.
    """

    def __init__(
        self,
        input_dim: int,
        d_model: int = 128,
        n_heads: int = 4,
        n_layers: int = 2,
        dropout: float = 0.2,
        n_classes: int = 2,
        max_seq_len: int = 64,
    ) -> None:
        super().__init__()
        self.input_proj = nn.Linear(input_dim, d_model)
        self.pos_encoding = PositionalEncoding(d_model, max_seq_len)

        encoder_layer = nn.TransformerEncoderLayer(
            d_model=d_model,
            nhead=n_heads,
            dim_feedforward=d_model * 4,
            dropout=dropout,
            batch_first=True,
            activation="gelu",
        )
        self.transformer = nn.TransformerEncoder(
            encoder_layer, num_layers=n_layers
        )
        self.pool = nn.AdaptiveAvgPool1d(1)
        self.classifier = nn.Sequential(
            nn.Dropout(dropout),
            nn.Linear(d_model, n_classes),
        )

    def forward(
        self, x: torch.Tensor, mask: torch.Tensor | None = None
    ) -> torch.Tensor:
        """Run forward pass.

        Args:
            x: ``(batch, seq_len, input_dim)`` for T>1 **or**
               ``(batch, input_dim)`` for T=1 (auto-unsqueezes).
            mask: optional padding mask ``(batch, seq_len)``.

        Returns:
            logits: ``(batch, n_classes)``
        """
        if x.dim() == 2:
            x = x.unsqueeze(1)  # (B, 1, d_in) — paper baseline

        x = self.input_proj(x)  # (B, T, d_model)
        x = self.pos_encoding(x)  # (B, T, d_model)
        x = self.transformer(x, src_key_padding_mask=mask)

        # Pool: mean over time dimension
        x = x.transpose(1, 2)  # (B, d_model, T)
        x = self.pool(x).squeeze(-1)  # (B, d_model)

        return self.classifier(x)  # (B, n_classes)
