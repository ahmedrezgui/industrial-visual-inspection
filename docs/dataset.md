# MVTec AD dataset

This project uses the original [MVTec Anomaly Detection Dataset](https://www.mvtec.com/company/research/datasets/mvtec-ad) by MVTec Software GmbH. The initial subset pairs an object (**bottle**) with a repeating texture (**grid**). These categories exercise different image structures while keeping the download small.

## Access and license

Read MVTec's terms before downloading. The images and annotations are covered by [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). MVTec prohibits commercial use of the dataset. Sharing licensed material requires attribution, a license link and an indication of changes. Shared adaptations must follow the ShareAlike terms. Contact MVTec if the intended use is unclear.

Use the [official downloads](https://www.mvtec.com/company/research/datasets/mvtec-ad/downloads). MVTec lists bottle at 148 MB and grid at 153 MB, compared with about 4.9 GB for the full benchmark. Reserve at least 1 GB for the two archives, extraction and local reports. Use a tool with tar and XZ support. No dataset is included in the repository.

## Directory layout

Extract the two category archives into the same directory. Keep the original filenames and use the directory **above** the categories as the dataset root. Store it outside the checkout or under the ignored `data/` directory. Keep raw images, masks and generated previews out of version control.

```text
mvtec_ad/
  bottle/
    train/good/<id>.png
    test/good/<id>.png
    test/<defect>/<id>.png
    ground_truth/<defect>/<id>_mask.png
  grid/
    ...
```

Only defect-free examples belong in training. A defective test image pairs with its pixel mask by category, defect name and filename stem. The same numeric stem can occur in several folders. Never join images and masks by position in two sorted lists.

Keep the official test set sealed for final evaluation. File checks and counts can cover both splits. Make preprocessing decisions and estimate thresholds using training data and a separate holdout drawn from it.

## Reference

Paul Bergmann, Michael Fauser, David Sattlegger and Carsten Steger. [MVTec AD — A Comprehensive Real-World Dataset for Unsupervised Anomaly Detection](https://www.mvtec.com/fileadmin/Redaktion/mvtec.com/05_research_teaching/datasets/mvtec_ad.pdf), CVPR 2019.
