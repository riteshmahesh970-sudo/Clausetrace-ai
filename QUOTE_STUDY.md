# The right page can still give the wrong answer

[ClauseTrace AI](./README.md) · [Experiment](./quote_study.py) · [Original search code](./engine.py)

A student asked when the North Campus reading room closed on weekdays. Search returned the right page and quoted **5 pm on Saturday**. A page-level test counted that as a success.

I added a second check. For each accepted answer, the document and page must match the label, and the quoted sentence must contain every required phrase. An unanswered question with a known answer counts as a miss.

## What changed

The experiment keeps the same index, ranker and acceptance rules. It changes only the choice of sentence within a passage. For questions about a day or duration, a matching cue can outweigh one extra matching word plus an adjacent pair of words. A sentence with no shared words gets no bonus. Each quote must occur verbatim in the passage.

| Check on the three fictional handbooks | Original | Experiment |
| --- | ---: | ---: |
| Accepted answers on the correct page | 14/15 | 14/15 |
| Correct page and all required phrases | 12/15 | **14/15** |
| Unsupported questions declined | 5/5 | 5/5 |

**Weekday closing time** · North Campus Handbook, page 1

| Original quote | Experimental quote |
| --- | --- |
| On Saturdays, the reading room closes at 5 pm. | The reading room closes at 9 pm from Monday to Friday. |

**Robotics kit loan duration** · Maker Lab Field Guide, page 3

| Original quote | Experimental quote |
| --- | --- |
| To reserve a robotics kit, submit the team name and course code through the project portal. | A team can keep the kit for 30 days. |

## The remaining miss

South Campus allows a 90-minute study room booking. North Campus allows two hours. For a question about South Campus, the North passage ranked first (0.33907) and the South passage second (0.21611). Both fell below the 0.35 cutoff, so the system declined to answer. Lowering the cutoff alone would risk returning the wrong campus rule. The next test should vary campus names while keeping the rest of each question fixed.

## Reproduce it

From the repository root, use [the project setup instructions](./README.md) to install the dependencies in a Python 3.12 environment. Run both commands from that environment.

```sh
python quote_study.py
python quote_study.py --json > quote-results.json
```

The first command prints both scores, each failure and the results of eight sentence pairs tested in both orders. The second exports the exact phrases and top two hits for each handbook question. The experiment runs locally and leaves the application unchanged.

**Limits.** These are small development examples. The phrase labels and rule were developed with the questions in view. A phrase match cannot establish that every claim is correct. The 16 additional checks cover sentence selection only. Testing on unseen documents is still needed. This experiment was developed with AI assistance.
