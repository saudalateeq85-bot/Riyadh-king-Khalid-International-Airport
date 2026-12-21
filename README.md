# Riyadh Air International Airport — 3D Model

A realistic, original, monumental Saudi-inspired international airport 3D model built in **Blender 4.0+** using reproducible Python automation, stored and versioned on **GitHub** so it can be inspected directly from an **iPad** (no desktop software required to review progress!).

> **Scope:** 3D architectural modelling only (no game code, scripts, or multiplayer systems yet). All geometry and materials are original and inspired by world-class aviation hubs.

---

## Live Preview Renders — Phase 1 (Master Layout & Scale)

### Aerial Masterplan Overview
![Aerial Overview](renders/phase1_aerial_overview.png)

### Top-Down Orthographic Layout (`1 unit = 1 meter`)
![Top-Down Masterplan](renders/phase1_topdown.png)

### Main Terminal Approach (Curved Roof & Drop-Off Canopy)
![Main Terminal Hero](renders/phase1_terminal_hero.png)

### Airside Concourses & Boarding Bridges
![Apron and Concourses](renders/phase1_apron_concourse.png)

### 90 m Sculptural Air Traffic Control Tower
![Control Tower](renders/phase1_control_tower.png)

---

## Viewing the 3D Model on iPad

- **Best for instant browsing:** Scroll the preview renders above in the GitHub app or Safari.
- **Interactive 3D right in GitHub:** Open [`exports/riyadh_air_airport_phase1.stl`](exports/riyadh_air_airport_phase1.stl) — GitHub renders a rotatable 3D preview directly in the browser!
- **Full colored 3D model (`.glb`):** Download [`exports/riyadh_air_airport_phase1.glb`](exports/riyadh_air_airport_phase1.glb) and open it in any iPad 3D/AR viewer (such as Shapr3D, Nomad Sculpt, Polycam, or a free glTF web viewer).
- **Master Blender source (`.blend`):** [`blender/riyadh_air_airport_phase1.blend`](blender/riyadh_air_airport_phase1.blend) — organized with the full `RIYADH_AIRPORT` collection hierarchy, PBR materials, saved cameras, and Nishita Riyadh sky lighting.

---

## Airport Masterplan Highlights

| Feature | Specification |
| :--- | :--- |
| **Site Envelope** | `4,800 m × 3,000 m` (1:1 metric scale) |
| **Main Passenger Terminal** | `440 m × 240 m × 28 m` double-curved vaulted roof + glazed airside spine |
| **Concourses A, B & C** | 3 symmetrical piers (`380 m × 46 m × 16 m` each), **8 gates per concourse (24 total)** |
| **Runways** | Dual parallel Code F runways (`3,800 m × 60 m` + shoulders & blast pads) |
| **Taxiways** | Parallel Taxiways B & C (`190 m` ICAO Code F separation), Apron Taxilane A, cross connectors |
| **Cargo Terminal** | West flank `280 m × 110 m` hall, cold-storage annex, truck docks & 4-stand freighter apron |
| **Aircraft Hangars** | East flank MRO complex: 2 wide-body clear-span hangars + 1 medium hangar + workshop |
| **ATC Tower** | Sculptural **94 m** spire / fluted Najdi-inspired shaft with 360° glass cab & technical plinth |
| **Landside & Plaza** | Dual carriageway approach, elevated departure viaduct, 2 parking decks, twin oasis pools & palms |

### Brand Color Palette
- **Deep Midnight Indigo:** `#140A2E`
- **Royal Amethyst:** `#3B1E7A`
- **Champagne Gold:** `#D4AF37`
- Paired with warm Riyadh limestone, solar-tinted low-iron glass, honed concrete, and weathered airfield asphalt.

---

## Repository Structure

```text
.
├── README.md                              # Project overview & iPad-friendly previews
├── VISUAL_REFERENCES.md                   # Curated architectural photos & ICAO standards
├── docs/
│   └── MASTERPLAN.md                      # Exact coordinates, dimensions, materials & collections
├── scripts/
│   └── phase1_masterplan.py               # Reproducible Blender Python builder script
├── blender/
│   └── riyadh_air_airport_phase1.blend    # Master Blender scene file
├── exports/
│   ├── riyadh_air_airport_phase1.glb      # Textured/colored 3D export (iPad & pipelines)
│   └── riyadh_air_airport_phase1.stl      # Native GitHub interactive 3D preview mesh
└── renders/
    ├── phase1_topdown.png
    ├── phase1_aerial_overview.png
    ├── phase1_terminal_hero.png
    ├── phase1_apron_concourse.png
    └── phase1_control_tower.png
```

---

## Development Roadmap

- [x] **Phase 0:** Environment setup, web research ([VISUAL_REFERENCES.md](VISUAL_REFERENCES.md)), and masterplan design ([docs/MASTERPLAN.md](docs/MASTERPLAN.md))
- [x] **Phase 1:** Master layout, true-scale blockout, dual runways, 3 concourses (24 gates), cargo, hangars, tower & roads
- [ ] **Phase 2:** Main terminal architectural exterior detailing (skylight coffers, Najdi lattice screens, refined curtain walls)
- [ ] **Phase 3:** Detailed modular Concourses A, B & C + articulated jet bridges & gate lounges
- [ ] **Phase 4:** Detailed Cargo Terminal, ATC Tower cab interior, Hangars & Parking Garages
- [ ] **Phase 5:** Runways, taxiways, curved fillets, ICAO markings, airfield lighting & desert landscaping
- [ ] **Phase 6:** Detailed terminal interiors (check-in islands, oasis atrium, lounges, retail & seating)
- [ ] **Phase 7:** High-end PBR materials, golden-hour & dusk/night lighting scenarios, bilingual signage
- [ ] **Phase 8:** Final optimization, geometry cleanup, and showcase render gallery

---

## Rebuilding Locally (Optional)

If you ever open this project on a desktop with Blender 4.0+:

```bash
blender --background --python scripts/phase1_masterplan.py
```
