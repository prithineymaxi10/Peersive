# Notebook mood reader: how it was trained and how well it works

The Notebook reads a page as **negative, neutral or positive** and picks a quote and a story to match. This is the model behind it.

## Training data (all public, all English)

| Data | Size | Used for |
|---|---|---|
| NLTK `twitter_samples` | 10,000 posts (5,000 positive, 5,000 negative) | positive vs negative. The labels came from emoticons, so emoticons are removed before training |
| Pang & Lee `sentence_polarity` v1.0 | 10,662 review sentences (half positive, half negative) | positive vs negative |
| Pang & Lee `subjectivity` v1.0, the objective half | 5,000 plain-fact sentences | the *neutral* class |
| `data/diary_check.csv` (written for this project) | 110 first-person diary lines (40 positive, 40 negative, 30 neutral) | **testing only, never used to train** |

`python scripts/train_sentiment.py` downloads the three public collections (about 16 MB), trains, evaluates and writes `server/ml/models/sentiment.npz` (about 408 KB, plain arrays, no pickle). The collections themselves are not shipped.

## The model

1. **TF-IDF + logistic regression** over words and word pairs (40,986 features, negations joined to the next word) learns positive vs negative from the labelled text.
2. **VADER** (Hutto & Gilbert 2014, MIT licence) scores the text from a human-rated word list with rules for negation and emphasis.
3. A final **3-class logistic regression** combines them: the two scores, whether VADER found no feeling words, their interaction and the TF-IDF model's confidence. It is trained on *cross-domain* out-of-fold scores (posts are scored by a model that never saw posts, and the same for sentences), so it learns how far to trust the data-trained part on writing it has not seen. A diary is such writing.
4. **Your own mood scale.** After ten pages with a mood rating, a ridge regression maps the score onto your 1-5 scale. It is used only if it beats guessing your average in leave-one-out testing.

## Results

| Test | Result |
|---|---|
| 5-fold cross-validation, learner bake-off, positive vs negative | logistic regression 76.9%, linear SVM 77.0%, naive Bayes 77.6% (all within noise of each other) |
| Held-out 15% of the public data (3,100 texts), positive vs negative | **76.8%** accuracy, AUC 0.858 (TF-IDF alone 78.0%) |
| **110 diary lines, three classes** | **90.9%** accuracy, macro-F1 0.907; positive vs negative 92.5% (AUC 0.996); neutral lines recognised 93% |
| Same diary lines, baseline: the VADER word list alone | 89.1% |
| Same diary lines, TF-IDF model alone (cannot say neutral) | 77.5% on the positive/negative lines only |
| Train on posts, test on sentences / the reverse | 57.5% / 64.2% |

## Limitations

- **The held-out public score (about 77%) is the real ceiling for this kind of data**: the posts were labelled by emoticons and the review snippets are short and often ambiguous. The stack is tuned for unfamiliar writing, so on the held-out *public* data it is slightly below the TF-IDF model alone (76.8% vs 78.0%) and much better on diary lines.
- **The cross-domain numbers show why a model trained on one kind of text fails on another** (57% and 64%), which is why the word list is part of the stack.
- **The 110 diary lines were written by the project author**, in the same plain style as the sample pages. Treat 91% as a sanity check, not a promise; real diaries with sarcasm, mixed feelings, slang or other languages will score lower.
- **Neutral means "no strong feeling found"**, not "calm".
- The sample notebook pages in the demo data have moods generated from screen time, not from the words, so the personal calibration usually finds nothing to learn there; it only switches on when it beats your average on your own pages.
- Nothing leaves your computer: the model runs locally on the text you are writing.

The 13th notebook, `notebooks/13_pretrained_sentiment_stack.ipynb`, repeats the training and testing step by step.
