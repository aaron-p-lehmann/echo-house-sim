import shared  # noqa: F401  puts ../party and ../lib on the path for the tests
import labels  # ../lib/labels.py: TEST_LABELS picks which tests run (./run_tests.sh LABEL ...)


def pytest_collection_modifyitems(config, items):
    """With TEST_LABELS set, keep only the tests whose module LABELS share one of them."""
    want = labels.wanted()
    if not want: return
    keep = [i for i in items if set(getattr(i.module, "LABELS", ("golem", "room-31"))) & want]
    config.hook.pytest_deselected(items=[i for i in items if i not in keep]); items[:] = keep


def pytest_sessionfinish(session, exitstatus):
    if exitstatus == 5 and labels.wanted(): session.exitstatus = 0   # none of the golem's tests had those labels
