# Visual evidence

These screenshots are actual renders of the working local review interface. The [walkthrough](recordings/walkthrough.mp4) records automated browser interactions, not manual development or a production system.

| View | Screenshot |
|---|---|
| Public cohort, monthly arrivals and service table | [Operations](screenshots/operations.png) |
| Service denominator, closure distribution and unknown-outcome bounds | [Service detail](screenshots/service-detail.png) |
| Reproducible service/month selection and CSV export | [Filtered month](screenshots/filtered-month.png) |
| Source statuses, reconciliation and outcome exceptions | [Data quality](screenshots/data-quality.png) |
| Dependencies from the actual dbt manifest | [Model lineage](screenshots/model-lineage.png) |
| Executed fixture/replay checks | [Recovery checks](screenshots/recovery-checks.png) |
|390 px overview | [Mobile review](screenshots/mobile-review.png) |
|390 px native detail drawer | [Mobile service](screenshots/mobile-service.png) |

The capture helper waits for entrance animations to finish. Drawer screenshots use the viewport rather than a stitched full page. SHA-256 hashes and browser assertions are in [browser-validation.json](../tests/browser-validation.json).
