# KinotaWorld compatibility fixes, 2026-12-15

Baseline: 0da9f346108f165f870c4fa7c61aced417b24d97, Minecraft 1.21.1 / NeoForge 21.1.267.
Analysis of the supplied server log and checksum-verified original mod JARs.

## Deployment

1. Run Update KinotaWorld server in plan mode with apply_compatibility_fixes enabled.
2. Keep archive_extra_mods, cleanup_retired_configs, sync_existing_configs and replace_modified_configs disabled. Leave previous_pack_commit blank.
3. Review Summary, including any manually edited compatibility files that were preserved.
4. Stop the server, create a full backup, then run deploy with the same options and server_stopped_and_backed_up checked.
5. Update client Packwiz instances before connecting. The new Dimensional Doors whitelist must match the server. Existing modified client configs may require adding the five doors manually.
6. Restart the server. Check the next latest.log, a test login, dimensional doors, Malum repairs, Avaritia/Botania recipes and Sable vehicles. No world reset or repeat pregeneration is required.

The migration changes only two live config settings, starting from the actual remote JSON. It preserves all other values, leaves unrecognized configs alone and archives the original before replacement.
It also archives the exact old Immersive Portals 6.0.7 JAR if present and the Immersive Aeronautics replacement is in the verified pack. The two JARs have overlapping mod IDs. Vanishmod and Inv View are unrelated and are left alone.
All existing custom data and scripts are preserved by default, including any local file at a newly added override path.

## Changed

- Dimensional Doors: add oak, spruce, jungle, dark oak and mangrove doors to the whitelist. Do not change the whitelist mode or the existing entries.
- PneumaticCraft: disable only the incompatible original Botania API integration. Both mods stay installed.
- Malum: retain vanilla repair recipes without the uninstalled Farmer's Delight, update Occultism and Botania repair recipe schema and Create milling output format.
- Botania: use AvaritiaNeo's registered extreme shaped serializer and neutronium ingot identifier. Preserve ingredient counts and pattern, padding to the 9x9 table.
- Spectrum, HexAutomata, Thaumic Tinkerer and CreateBB: correct the observed recipe format errors.
- Create Connected and CreateBB: guard recipes/loot tables referencing missing optional items using NeoForge item_exists. Original loot and ingredients remain available when the items are registered.
- Smokeleaf Industries and the Create wrench tag: fix bad tag references without replacing other mods' tag contributions.
- Copycats: reference the catwalk through an optional block tag so physics properties only apply if the block exists.
- Recalculate every changed Packwiz hash.

## Remaining checks after launch

The game was not launched in the patch authoring environment. JSON, Packwiz hashes, JAR origin hashes and targeted migration tests were checked. Runtime loading, gameplay and actual reduction in errors require the next server log.
WorldEdit 7.3.8 is already the latest release listed for 1.21.1 NeoForge; its block property cast exception requires separate upstream investigation, so no speculative downgrade.
Power Grid 0.6.2 lacks the native binary in its original JAR and falls back to Java; do not install an unverified binary.
ProjectE reports 198 EMC warnings (79 distinct messages). These include rounding and cross-mod conversion mismatches. Review the actual generated EMC map and reachable recipes before changing economy values; retain exploit logging and the existing custom EMC settings for now.
EnderIO inherited Malum smelting recipes, AdPother coremod, HexCC access transformer, missing optional mixin targets and update checker warnings require retesting/upstream fixes; no blanket deletion of mods or warning suppression.
The original log shows Java 25; recommend Java 21 in the hosting panel for this pack. Verify DirectAuth with a test reconnect and inspect TPS/MSPT using spark.
