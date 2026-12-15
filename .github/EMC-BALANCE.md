# ProjectE EMC balance, 2026-12-15

Baseline: 08596f9212591a7d918a448f46fa9ce3a22e50fe.
The joined-player log contains 234 EMC warnings, 78 distinct messages repeated three times. Some are fractional rounding or conversions whose outputs are already cheaper than their inputs; the warning count is not a count of confirmed duplication loops.

## First pass

The 42 caps target the largest fixed-EMC discrepancies that have clear, low-cost inputs in the log.

| Target | Previous observed value | Cap |
| --- | ---: | ---: |
| Gravel | 4 | 1 |
| Blackstone | 4 | 1 |
| Cobbled deepslate | 2 | 1 |
| Flint | 4 | 1 |
| Gunpowder | 192 | 180 |
| Coal | 128 | 32 |
| 5 kinds of living coral blocks | 64 | 4 |
| 5 kinds of living corals and fans (10 items) | 16 | 1 |
| 20 music discs and the creeper-drop-disc tag | 2048–40960 | 1728 |

Flint is capped together with gravel because a cheaper gravel anchor should not create a new profitable conversion. Gunpowder stays near its original price (180 EMC, divisible by nine for the pinch recipe). The original Botania flint-to-gunpowder mana infusion is disabled because its 200 mana cost is not priced by the EMC mapper. Only that one built-in recipe is disabled. Gunpowder-to-flint and other acquisition methods are unchanged. Coal is aligned to the existing charcoal anchor. Fuel values derived from coal and recipes that consume repriced items may change. Other fixed resource anchors, metal prices, custom ore restrictions, stored player EMC, knowledge, vanilla recipes and the world are not edited by the patch.

Both the native ProjectE conversion resource and custom EMC config are updated. ProjectE merges conversion resources for a given ID from low to high priority. The added resource uses the original defaults ID and changes only selected before values, without replacing other groups or values. The live custom config migration preserves unrelated entries and does not raise existing lower custom entries. The actual mapping must be checked at runtime because other mods can supply additional conversions.

## Deployment

1. Update the GitHub repository with the patch.
2. Run Update KinotaWorld server in plan mode with apply_emc_balance enabled. Leave all other archive/config modification options disabled.
3. Expect two JSON files to install (the conversion resource and the disabled recipe override) and custom_emc.json to be replaced only if changes are needed. Other configs and mods stay unchanged.
4. Stop the server and back it up, including player data, before running deploy using the same options and the stopped-and-backed-up confirmation.
5. Restart and connect. Verify the displayed EMC value of gravel, flint, coal, gunpowder, a living coral block and representative music discs. ProjectE's multiplayer EMC map is authoritative on the server.
6. Send the new latest.log after login. Compare distinct warnings rather than the repeated count.

Check the actual displayed EMC prices before treating any exploit as fixed. Clay/slime, metal rounding/forced alloy conversions, tiny fractional slab values and suspicious template warnings need the actual recipe-mapping graph to distinguish genuine loops from warnings. Preserve those prices until that data is available. If needed, temporarily enable dumpToFile in config/ProjectE/mapping.toml and restart, then retrieve config/ProjectE/mapping_dump.json from the server; turn dumpToFile back off after collection. Keep usePregenerated=false and logFoundExploits=true.

## Validation

Original ProjectE JAR was checksum-verified against the pack. The merge format was cross-checked against ProjectE's 1.21.1 CustomConversionMapper, CustomConversionFile, FixedValues and example_custom_conversion.json. Packwiz hashes and Python migration tests were checked on a clean copy. No game server was launched in the patch-authoring environment.
