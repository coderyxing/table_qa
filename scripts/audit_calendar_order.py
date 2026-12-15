"""Compare executed date scopes in frozen trajectories. No QA or rescoring."""
from pathlib import Path
from scripts.run_failure_readout import load_cases, DATASETS
from tableqa.calendar_order import execute_date
from tableqa.core import TableState, ExecutionError, execute


def audit(sample, plan):
    if plan["status"] != "prepared":
        return []
    table = sample["table"]
    calendar = {f"c{i}" for i,h in enumerate(table["headers"])
                if h.strip().casefold() in {"date", "first broadcast", "air date", "release date"}}
    state = TableState.from_table(table)
    changes = []
    for op, step in zip(plan["operations"],plan["trace"],strict=True):
        if op != step["operation"]:
            raise ValueError("Unmatched operation")
        if op.get("column") in calendar and op.get("type") == "text" and (
                op["op"]=="sort" or op.get("cmp") in {"gt","lt","ge","le"}):
            try:
                state, _ = execute_date(state, op)
            except ExecutionError:
                return ["unsupported"]
            changes.append((step["after"]["row_ids"],state.row_ids))
        else:
            state = execute(state, op)
    if changes:
        return [changes,plan["trace"][-1]["after"]["row_ids"],state.row_ids]
    return []


if __name__ == "__main__":
    root = Path("runs/literature-development-20261210/transfer-retained")
    for ds in DATASETS:
        for i,(sample,plan,_) in enumerate(load_cases(root,ds)):
            result = audit(sample,plan)
            if result:
                print(ds,i,result)
