"""Aggregate JavaScript/TypeScript evidence."""
import sys
from aggregate_safe import aggregate
if __name__ == '__main__':
    aggregate(sys.argv[1] if len(sys.argv)>1 else 'results/js', 'javascript-typescript')
