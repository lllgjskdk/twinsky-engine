# DashaFlow

Based on DashaFlow 1.1.0 by Adarsh J. The original MIT notice is in
[LICENSE](LICENSE). See [UPSTREAM.md](UPSTREAM.md) for the source revision.

TwinSky uses its own Skyfield and JPL DE440 implementation, shared calculation
lock, sidereal profiles, divisional methods, solar-year periods, strength inputs,
Ashtakavarga and avastha adjustments. The public package redirects imports
into twinsky_engine. No Swiss Ephemeris runtime or JHora software is bundled.
