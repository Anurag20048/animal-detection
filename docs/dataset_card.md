# Dataset card — not supplied

The uploaded source archive contains no dataset directory, data.yaml, annotation files, split manifest, original images, or training/evaluation metrics. There is no actual class distribution or labeling quality evidence. Never infer dataset composition from a checkpoint filename.

Prepare licensed local YOLO-format data, with images and labels directories for train, val and test, and a data.yaml listing names and split paths. A label line is class ID and normalized center x, center y, width, height. Empty label files can explicitly identify background/negative samples; missing label files require review.

Run `python -m training.dataset_audit path/to/data.yaml`. It verifies image decodability, label existence, ID and box validity, per-split class counts, and exact SHA-256 duplicate leakage. Review near-duplicate photos and group related frames by recording, source/site or individual before splitting; exact duplicates alone are insufficient. Augment training only. Keep the test split independent and document permissions, collection period, labels, negative examples, distribution, source groups, sensitive locations and intended use. Evaluate with `training.evaluate` only after this review.
