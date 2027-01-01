#!/usr/bin/env python3
"""Compatibility wrapper; all eight maps now live in build_all_strategy_holdings_heatmaps.py."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
if __name__ == '__main__':
    from build_all_strategy_holdings_heatmaps import main
    main()
