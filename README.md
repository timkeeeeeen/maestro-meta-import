# Maestro Meta Import

Turn an ad-level Meta Insights JSON export into the 18-column CSV used by [Maestro’s B2B ads report](https://maestrogtm.com/facebook-ads-reporting-template/). The converter runs locally with Python 3.10 or later. It has no dependencies and makes no network requests.

## Try two fictional ads

```sh
python3 meta_import.py example.json --action lead --out delivery.csv
```

The two ads spent $4,000 and received 120,000 impressions and 1,120 link clicks. Meta attributed 50 leads. Your CRM tells you how many qualified or booked a meeting.

## Compare cost per lead with cost per held meeting

The cheaper ad by lead cost can cost more per held meeting. [Read the worked example](lead-cost-vs-held-meetings.ipynb) or [run it in Colab](https://colab.research.google.com/github/timkeeeeeen/maestro-meta-import/blob/main/lead-cost-vs-held-meetings.ipynb). Change the fictional attendance counts to see when the decision flips. Keep real CRM records out of the shared notebook.

## Use your own data

1. Export one ad account, one currency and one inclusive date range. Request ad-level totals for the whole period without breakdowns. Save all rows as a JSON array, or use a single complete response with a `data` array. If Meta returns a next page, collect every page and combine its rows first. Never include credentials or paging links in files you share.
2. Select exactly these fields. The included example shows the expected shape.

   ```text
   account_id,account_currency,campaign_id,campaign_name,adset_id,adset_name,ad_id,ad_name,date_start,date_stop,spend,impressions,inline_link_clicks,actions
   ```

3. Replace `example.json` with your file and `lead` with the exact `action_type` you use. The converter reads its `value` and uses `inline_link_clicks` for link clicks. It preserves the account ID as supplied. Use the same account ID and action name in your report setup.
4. Import the CSV in the Meta field of the [browser report](https://maestrogtm.com/facebook-ads-reporting-template/tools/facebook-ads-report/index.html). You still need the setup, CRM and mapping files. The [reporting guide](https://maestrogtm.com/facebook-ads-reporting-template/#prepare-the-meta-import) explains how to align them. If you open your CSV in a spreadsheet, import ID columns as text to preserve long numbers.

Missing action counts stop conversion by default. Use `--missing-zero` only when you have confirmed that absent entries in an existing actions array mean zero. A missing array always stops conversion.

The converter rejects duplicate ad IDs, extra fields, invalid counts, reversed dates, mixed reporting scopes and labels that could start spreadsheet formulas. It validates every row before opening the output and refuses to overwrite an existing file. It cannot detect a missing page from an already combined array or verify your attribution settings. Keep the original export so you can look up a source row by file and record number.

## Tests

```sh
python3 -m unittest -v
```

## Troubleshooting

Use [Discussions](https://github.com/timkeeeeeen/maestro-meta-import/discussions) for import questions. The [action count example](https://github.com/timkeeeeeen/maestro-meta-import/discussions/1) shows what happens when the selected action is missing. Please use fictional rows and omit credentials.
