# Data Lab editorial and release checklist

Complete this checklist for every notebook. A checked box is a documented review action, not a substitute for judgment.

## 1. Scope and question

- [ ] One analytical question is stated in plain language.
- [ ] The intended audience and practical use are clear.
- [ ] The design, estimand, comparison, outcome, time point, and effect direction are defined.
- [ ] Prespecified and exploratory analyses are distinguished.

## 2. Data governance

- [ ] Data are synthetic, public with documented license, or properly de-identified and authorized.
- [ ] No client dataset, confidential codebook, re-identification key, or patient-level identifier is present.
- [ ] Synthetic data are labeled as synthetic everywhere they appear.
- [ ] The data dictionary matches the analytical file.
- [ ] Inclusion, exclusion, transformations, missing values, units, and permitted values are documented.

## 3. Statistical review

- [ ] Denominators, events, units, and direction of effect are correct.
- [ ] The method matches the question, design, outcome, and estimand.
- [ ] Assumptions and relevant diagnostics are visible.
- [ ] Effect estimates and uncertainty are reported; a p-value is not treated as a verdict.
- [ ] Missing-data, multiplicity, subgroup, model, and sensitivity decisions are transparent where applicable.
- [ ] Causal, predictive, diagnostic, and descriptive claims are not conflated.
- [ ] The interpretation does not exceed what the design and data support.

## 4. Reproducibility

- [ ] A clean environment can run `python3 scripts/generate_synthetic_trial.py`.
- [ ] `python3 scripts/verify_reproducibility.py` passes.
- [ ] `python3 scripts/check_release_metadata.py` passes.
- [ ] `quarto render --profile review` completes without an error.
- [ ] `python3 scripts/check_rendered_site.py _review-site` passes.
- [ ] Code, data, output, and narrative agree.
- [ ] Package and software versions are visible.
- [ ] Download links work in the rendered review site.

## 5. References, rights, and claims

- [ ] Material methodological claims trace to primary or authoritative sources.
- [ ] Every URL resolves to the intended source.
- [ ] Code, figures, data, and quotations have appropriate rights and attribution.
- [ ] No guarantee of approval, publication, significance, defense success, or institutional endorsement is made.
- [ ] The educational and no-medical-advice limits are present.

## 6. Authorship, credentials, and automation

- [ ] The public credential is exactly `Andrie Udal, PhD, MSHDS`.
- [ ] `Dr.` and `PhD Medicine` do not appear unless the public credential decision has formally changed.
- [ ] The role is exactly `Healthcare Data Science Lead, ProWrite Medical Research Support`.
- [ ] The automation disclosure accurately describes material assistance.
- [ ] Andrie independently ran or reviewed the code and verified claims, outputs, and references.
- [ ] Andrie revised the draft as needed and personally approved the final version.
- [ ] Only after that approval, the pending notice was replaced with `Reviewed and approved by Andrie Udal, PhD, MSHDS`.
- [ ] `reviewed-date` was completed and `draft` was changed to `false`.

## 7. Publication and post-publication

- [ ] Production render excludes any other unapproved draft.
- [ ] The correct GitHub repository and Pages destination are configured.
- [ ] The final URL and commit identifier are recorded in `publishing-log.csv`.
- [ ] The live HTML, code blocks, chart, data download, and mobile layout were checked.
- [ ] The canonical ProWrite article links to the notebook only after the live URL is verified.
- [ ] `crosslink-registry.csv` was updated.
- [ ] The notebook was rechecked after 24 hours.

## Approval record

Notebook:

Reviewer:

Review date:

Commit:

Decision: Approve / Revise / Do not publish

Material issues and resolutions:
