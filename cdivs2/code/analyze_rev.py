"""Reverse direction (REV_Protocol v1.0, section 9): the frozen analyze2 with N_FEAT = 77 and nothing else changed.
usage: as analyze2.py"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import analyze2
analyze2.N_FEAT = 77
analyze2.main()
