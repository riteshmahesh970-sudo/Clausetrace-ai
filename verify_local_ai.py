"""Opt-in end-to-end CPU checks. Run after setup. No internet or personal files needed."""

from engine import Store
from research import Research


def require(ok, message):
    if not ok:
        raise RuntimeError("Check failed: " + message)
    print("PASS", message)


def main():
    store, ai = Store(":memory:"), Research()
    try:
        loan = ai.ask(store, "How long can I keep a borrowed computer?", True, draft=False)
        require(loan["retrieval"] == "hybrid" and bool(loan["sources"])
                and loan["sources"][0]["method"] == "semantic"
                and "laptop" in loan["sources"][0]["quote"], "MiniLM retrieves a paraphrased question")
        scoped = ai.ask(store, "What is the minimum CGPA?", True, "late")
        require(scoped["mode"] == "generated" and "7.0" in scoped["draft"]
                and scoped["citation"] == "S1" and scoped["sources"][0]["doc"] == "late",
                "Qwen answers from the revised PDF and the app links the source")
        both = ai.ask(store, "What is the minimum CGPA?", True)
        require(both["mode"] == "disagreement" and "draft" not in both,
                "No single answer for disagreeing notices")
        missing = ai.ask(store, "Who won the football championship?", True)
        require(missing["mode"] == "no_match", "No answer for a missing fact")
    finally:
        ai.drafter.close()
        store.db.close()


if __name__ == "__main__":
    main()
