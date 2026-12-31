"""run.py: run evals from the command line.

    python -m cwyd.evals.run baseline agent agent_no_docs --repeat 3

The dataset comes from CWYD_DATASET (default synthea) and the model from CWYD_BOT_MODEL (default Gemini).
"""

import argparse

from cwyd.agent.bots import agent, baseline
from cwyd.evals.harness import run_eval

BOTS = {
    "baseline": baseline,
    "agent": agent,
    "agent_no_docs": lambda q: agent(q, use_docs=False),   # the ablation
}

parser = argparse.ArgumentParser(description="Run one or more bots over the eval set.")
parser.add_argument("bots", nargs="+", choices=BOTS, help="which bots to run, in order")
parser.add_argument("--repeat", type=int, default=1, help="how many runs of each bot (for variance)")
args = parser.parse_args()

for _ in range(args.repeat):
    for name in args.bots:
        run_eval(BOTS[name], name)
