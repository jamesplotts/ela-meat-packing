# Ela Meat Packing Plant

Mod Catalog: https://jamesplotts.github.io/railroader-mods/#mod=ela-meat-packing

An industry & live-scenery mod for Railroader 0.6 (Maintenance of Way) that adds **Ela Meat Packing Co.** on the flat north bottomland at Ela, across the mainline from Baxterville's Ela Goldmine and spurred off the Ela passing siding (`Sl8e`).

## Layout & Tracks

The spur leaves the Ela passing siding (`Sl8e`) west of Ela Farm Supply (`Nkbia`–`Nootp` is split cleanly with a new switch while preserving `Sl8e`, leaving both Baxterville's Ela Goldmine and RE.Ela untouched) and fans out onto a four-track industrial complex:

- **MP-1 — Reefer & Icing Dock (`~167 m` spot)**: Runs along the Union Ice Co. elevated reefer icing platform, the brick Butcher & Packing Plant, modular loading dock, and Cold Storage & Shipping House. Loads **Meat** (`scold/meat`) into refrigerated boxcars (`R*,XM` — works with dedicated reefer mods and falls back to `XM` boxcars).
- **MP-2 — Stockyard Unloading (`~80 m` spot)**: Runs along **5 north railcar chutes spaced on exact 1-car centers (`12.90 m`)** feeding a continuous North Unloading Alley across all 12 holding pens. Unloads **Livestock** (`scold/livestock`) from stock cars (`S*`, including D&RGW `SM` stock cars).
- **Stockyard Holding Siding (`~92 m` straight)**: Runs parallel immediately north of MP-2 (`5.72 m` track centers, capacity 6–7 extra stock cars) for staging inbound loaded cuts or holding empties clear of the chutes.
- **MP-3 — Hide & Supply (`~46 m` spot)**: Runs along the Hide Curing & Supply House and modular loading docks. Ships **Hides** (`rr/hides`, `XM*` — can feed Parson's Tannery in Sylva) and receives **Block Ice** (`scold/block-ice`, `R*,XM`) and **Salt** (`rr/salt`, `XM*`).

All four switches are graded with frog height differences under `0.3 cm` (`2 cm` game tolerance) and flat `0.00%` industrial tracks.

## Live Animation, Crew & Lighting (0.2.0)

- **Live Cattle Herd & 5-Chute Unloading**: High-detail sculpted beef cattle (Holstein, Hereford, Black Angus coat variation) scale dynamically with live `scold/livestock` storage (empty yards when storage is empty, up to 24 head at full capacity). Cattle walk out of whichever stock car is unloading on MP-2 down its aligned chute, along the North Unloading Alley, and through swinging pen gates into their paddocks — and walk down the South Butcher Chute as livestock is processed.
- **19 Animated Swinging Gates**: Every alley-to-pen gate (12) and chute-bottom gate (5 north railcar chutes, South Butcher Chute, and West Semi Chute) smoothly swings open when cattle or cowboys pass through and latches shut behind them.
- **Railroader Crew Avatars**: 4 cowboys in custom sculpted Stetson hats patrol the stockyards strictly through open alleys and gates — and gather together in the central alley socializing whenever the yards are empty. The Plant Scale Clerk stays indoors in the Plant Office until a cattle semi arrives, then steps out to weigh and watch until it leaves the plant. Two additional plant workers patrol the docks and courtyard.
- **Animated 1940s–50s Cattle Semi Truck**: When the plant has an active contract or stock in the yards, a 4×2 conventional-cab semi tractor and slatted cattle semi-trailer arrive via `sy-wye-way` (yielding to trains occupying the plant lead crossing while ignoring mainline/siding traffic), split-weigh tractor axles then trailer tandems on the truck scale, sweep around the west gravel apron, swing open the hinged rear gates, back to the West L-Pen chute, unload live cattle, close the gates, tare-weigh empty on the scale, and depart — complete with spinning wheels, steering front axle, headlights, twin rear brake/tail lights, and twin white reverse lights.
- **Automated Dusk/Dawn Lighting**: Synced to Railroader's native `ClockDriver`, 10 vintage timber gooseneck yard light poles and 16 downward spotlights with glowing tungsten bulbs mounted under the overhead fixtures along the Union Ice Co. elevated icing platform warm up automatically at dusk and turn off at dawn. Crew avatars carry lit handheld lanterns strictly during night hours.

## Requirements

- Railroader `>= 0.6.0` with **Preferences > Features > Experimental > Allow Unsafe DLL Mods** enabled (for `ElaMeatPacking.dll`)
- **SCOLD LOAD ID** (`scold/scold`) for `scold/livestock`, `scold/meat`, and `scold/block-ice`
- **RTM Asset Pack** (`rtm.mow/asset-pack`) for sculpted cattle, Union Ice Co., delivery trucks, and crates
- A stock car mod with AAR `S*` car type and `Pounds` load units (such as *Rio Grande Rolling Stock*) to serve cattle orders

## Install

Extract the `ElaMeatPacking` folder from `ElaMeatPacking_0.2.2.zip` into `Documents\Railroader\Mods\`, enable **Allow Unsafe DLL Mods** in Preferences, and enable **Ela Meat Packing Plant** under **Mods** on the main menu.

Before loading an existing save with it for the first time, clear any cars off the Ela passing siding (`Sl8e`).

## Changelog

### 0.2.2
- Fixed daytime clock bug where adding `GameDateTime.Minutes / 60f` to `GameDateTime.Hours` (which is already fractional 0–24 hours) doubled the hour of day (`24.0` at noon!), causing workers to carry lit lanterns during the daytime

### 0.2.1
- Fixed stockyard gate triggering so gates only open when a cow or cowboy's path actually crosses through the gate doorway (instead of swinging open when walking past along the central or north unloading alley or grazing beside a fence)

### 0.2.0
- Added custom 6 ft timber stockyard pens (`stockyard-main-pen`, `stockyard-l-pen`) with 5 north railcar chutes on exact 1-car (`12.90 m`) centers, continuous North Unloading Alley, South Butcher Chute, and West Semi-Trailer Chute
- Added a parallel Stockyard Holding Siding north of MP-2 (`92.5 m` straight) for staging extra stock cars
- Added live articulated cattle herd tied to real `scold/livestock` storage, 5-chute railcar unloading, and South Butcher Chute processing
- Added 19 hinged swinging stockyard gates (all alley-to-pen and chute-bottom openings)
- Added 7 Railroader crew avatars (4 cowboys in custom sculpted Stetson hats with empty-yard socializing huddle, Scale Clerk who waits inside the Plant Office until the semi arrives, and 2 plant workers) with night-only lanterns
- Added full animated 1940s–50s semi tractor & slatted cattle trailer delivery cycle (lead crossing train yield, split inbound/outbound scale weighing, west turnaround, swinging rear doors, unloading cattle, headlights, twin brake/tail lights, and twin reverse lights)
- Added dusk/dawn automated lighting: 10 timber gooseneck yard light poles + 16 downward spotlights & glowing bulbs under the Union Ice Co. icing platform fixtures synced to `ClockDriver`
- Added custom seamless PBR base + DXT5nm normal textures and triangulated `.obj` models
- Fixed road grade crossing height on `sy-wye-way`, dock crate scaling, and `WorldTransformer` floating-origin synchronization on save load

### 0.1.0
- Initial 3-track Ela Meat Packing Co. industry layout, buildings, and ops definitions

## Tools

- `tools/design.py` generates `Data/Map.json` and `screenshots/plan.png` from the base map and verifies every curve radius, grade, and switch frog (`tools/track.py`).
- `tools/build_models.py` and `tools/build_animated_parts.py` generate the custom `.obj` meshes in `Models/`.
- `tools/gen_textures.py` generates the seamless PBR BaseColor and Unity DXT5nm Normal textures in `Textures/`.
