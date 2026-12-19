# KinotaWorld Stability Fixes 1.0.0

A dedicated-server-only NeoForge add-on for the exact pack versions in commit c0b34cf. Its Packwiz metafile links to the versioned JAR in this directory; change the filename and hashes on every future binary update. The source is included for audit and rebuilding. No third-party mod JARs are modified or embedded.

- DimDoors: send the returned payload to the remote player instead of handling it in the server context.
- WorldEdit: normalize a WorldEdit direction to an accepted serialized value for a non-DirectionProperty enum.
- Jade: report zero inventory slots for an invalid InvWrapper.
- Thaumaturge: contain the specific ArrayIndexOutOfBoundsException in champion bonus processing. The underlying failure has not been reproduced, and a failed champion bonus is not retried; normal drop listeners continue.
- Tag fixes: repair only the known invalid entries from the specific source packs, retaining all other contributions.
- Create Radar: normalize invalid tools categories in its crafting recipes before they are consumed.

The mixins are version-pinned and required. Retest before upgrading target mods. To build: use JDK 21, the actual pack's Minecraft server SRG JAR, NeoForge and its libraries, MixinExtras 0.5.5 from the NeoForge JAR, and the pack's mod JARs as the compile classpath. Compile src/main/java with javac -source 21 -target 21 -proc:none and package the resulting classes plus src/main/resources. Do not bundle the compile dependencies. The mod uses only the server-side mixin list.

Do not install the earlier portal-limits patch together with this replacement. Immersive Portals settings and JARs are intentionally unchanged.
