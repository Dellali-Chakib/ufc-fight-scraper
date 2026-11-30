## Schema version 2

The shared Pydantic model and exact CSV header mapping are in [scraper/contract.py](../scraper/contract.py). SQLite and JSON use the model's snake_case names. SQLite also has integer `id` for existing API routes. Missing values are Python/JSON null, SQL NULL and empty CSV cells. Numeric zero is a measured value. All accepted profiles are exported.

| CSV fields | Meaning |
| --- | --- |
| FighterID, SourceAthleteID, URL, Source | Stable app key, optional Drupal node number, canonical HTTPS athlete URL, and the literal UFC.com. |
| FavoriteAliases | Supported legacy favorite keys from corroborated/reviewed identity mappings. New UFC.com identities have no inferred name/numeric aliases; competing identities and tombstones block ambiguous names. |
| Name, Weight Class, Status | Displayed profile name, division (without the trailing word Division), and source bio status. |
| Height, Reach, Weight | Numeric inches, inches and pounds, including decimals. A displayed height of `0.00` is unusable source data: normalize to null with the raw text in a structured source-inconsistency warning. Normalized heights must still be positive; other numeric zero values retain their defined meanings. |
| DOB, Stance | Explicit ISO birth date from the athlete's JSON-LD and explicitly labeled stance when supplied. |
| SLpm, SApM | Significant strikes landed and absorbed per minute. |
| StrAcc, StrDef, TDAcc, TDDef | Significant striking accuracy, significant strike defense, takedown accuracy and takedown defense, as fractions from 0 through 1. |
| TDAvg, SubAvg | Displayed takedown average and submission average per 15 minutes. UFC describes submission attempt rates in its statistical reporting. The profile label verifies the time unit but does not explicitly say “attempts.” |
| Record, FightCount | Complete displayed career W-L-D and the sum of those three numbers. An incomplete record such as `11-2- (W-L-D)` yields null for both; raw text remains in structured warnings. Missing draws are never inferred as zero. No-contest totals are unspecified. |
| HistoryStatus | complete when the recognized UFC history reaches its terminal page and each historical entry can be classified, unknown when unavailable, incomplete when entries cannot be resolved. Completeness describes the source listing. |
| FightsInUFC, BadSample | Unique completed UFC bouts in complete history, and whether that count is below three. Both are null for unknown or incomplete history. Known zero is 0 and true. |
| LastFightDate, Most Recent Fight | Latest completed UFC date in complete history and elapsed days as of the data snapshot. Dates use UFC's displayed calendar day, compared with the UTC date at collection start. |
| PortraitURL, HeadshotURL | Explicit hero and optional headshot from the current athlete's linked history corner. Relative paths are resolved with their query parameters. Recognized placeholders are dropped. |
| Warnings | Comma-separated affected fields. The report contains source evidence keyed by profile URL. |

The US athlete page labels rate groups by statistic and time unit. The parser reads the accuracy percentage from the corresponding chart and treats blank chart values as missing. It retains reported values when labeled landed/attempted totals conflict with them. For example, Adesanya's archived chart shows 0% with an empty landed field, 11 attempts and a separate 0.05 takedown average. The warning records these observations. There is no imputation from prior publications. [UFC's explanation of submission attempt rates](https://www.ufc.com/news/ufc-191-numbers)

Only the athlete-results view supplies history pagination. Future dates are excluded. For past cards the parser requires an identifiable athlete corner, UFC event evidence, a completed outcome and a deduplication key. It accepts wins, losses, draws and no contests even when round or time is missing. Unrecognized event formats and unresolved outcomes leave the sample incomplete. A missing history section leaves it unknown. A scheduled-only recognized listing or an explicit empty history can yield a known zero. The directory can change during a crawl and UFC may omit historical bouts. Neither pagination nor structural validation independently establishes historical accuracy.

