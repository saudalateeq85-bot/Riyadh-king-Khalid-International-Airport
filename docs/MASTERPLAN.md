# Riyadh Air International Airport — 3D Masterplan & Technical Spec

## 1. Coordinate System & Scale

- **Scale:** `1 Blender Unit = 1.0 Meter` (real-world architectural scale)
- **Axes:**
  - `+Y` = North (Airside / Concourses / Runways)
  - `-Y` = South (Landside / Drop-off Curb / Parking / Approach Highway)
  - `-X` = West (Cargo Terminal & Concourse A)
  - `+X` = East (ATC Tower, Aircraft Hangars & Concourse C)
  - `+Z` = Up (`Z = 0.0 m` is flat airfield/apron ground level)
- **Site Envelope:** `4,800 m × 3,000 m` (`X: -2400..+2400`, `Y: -1100..+1900`)

---

## 2. Masterplan Layout & Dimensions

| Zone / Structure | Position (Meters) | Footprint & Height (W × D × H) | Key Features / Standards |
| :--- | :--- | :--- | :--- |
| **Main Passenger Terminal** | `X: -220..+220`, `Y: -220..+20` | `440 × 240 × 28 m` | Sweeping curved roof, monumental drop-off canopy, 3 floor levels (`0 / +7 / +14 m`) |
| **Airside Spine Connector** | `X: -325..+325`, `Y: -20..+40` | `650 × 60 × 18 m` | Glazed transfer gallery uniting Main Terminal with Concourses A, B, and C |
| **Concourse A (West)** | Centerline `X = -300`, `Y: +20..+400` | `46 × 380 × 16 m` | 8 contact gates (`A1–A8`: 4 West, 4 East), 75 m gate pitch |
| **Concourse B (Center)** | Centerline `X = 0`, `Y: +20..+400` | `46 × 380 × 16 m` | 8 contact gates (`B1–B8`: 4 West, 4 East), flagship lounge tip |
| **Concourse C (East)** | Centerline `X = +300`, `Y: +20..+400` | `46 × 380 × 16 m` | 8 contact gates (`C1–C8`: 4 West, 4 East), 75 m gate pitch |
| **Inter-Pier Aprons** | Between A↔B and B↔C | `254 m` clear (`300 m` C-to-C) | Dual Code E/F nose-in wide-body parking + central pushback taxilane |
| **Cargo Terminal** | `X: -1120..-680`, `Y: +60..+260` | `280 × 110 × 18 m` main hall | Cold-storage annex, landside truck docks, 4-stand freighter apron (North) |
| **Aircraft Hangars (MRO)** | `X: +680..+1120`, `Y: +60..+260` | Two `95×85×28 m` + One `75×65×22 m` | Clear-span wide-body maintenance bays + workshop annex + MRO apron |
| **Air Traffic Control Tower** | `X = +500`, `Y = +120` | `26 m` base → **90 m tall** | Sculptural Najdi-ribbed shaft, 360° cantilevered glass cab, technical block |
| **Runway 09L / 27R (Inner)** | `Y = +930`, `X: -1900..+1900` | `3,800 × 60 m` (+7.5 m shoulders) | ICAO Code F (75 m paved width), blast pads at both ends |
| **Runway 09R / 27L (Outer)** | `Y = +1350`, `X: -1900..+1900` | `3,800 × 60 m` (+7.5 m shoulders) | Parallel hub configuration with rapid-exit & cross-field taxiways |
| **Taxiways B & C** | `Y = +740`, `Y = +1160` | `25 m` wide (+ shoulders) | Exact **190 m ICAO Code F** runway-to-taxiway centerline separation |
| **Apron Taxilane A** | `Y = +580` | `25 m` wide | Main apron circulation spine feeding Concourses A, B, C, Cargo, and MRO |
| **Elevated Viaduct & Curb** | `Y: -300..-220` | `520 m` main frontage | Lower arrivals curb (`Z = 0 m`) & upper departures viaduct (`Z = +7 m`) |
| **Multi-Level Parking (×2)** | West (`X: -280`), East (`X: +280`), `Y: -550..-440` | `180 × 110 × 22 m` each | 5-level shaded decks framing the central oasis forecourt |
| **Ceremonial Forecourt Plaza** | `X: -160..+160`, `Y: -440..-300` | `320 × 140 m` | Landscaped desert oasis gardens, reflecting pools, shaded promenades |
| **Approach Highway** | `Y: -950..-680` | Divided dual carriageway | Connecting Riyadh city highway axis to arrivals/departures loops |

---

## 3. Blender Collection Structure

```text
RIYADH_AIRPORT
├── Airport_Exterior
├── Main_Terminal
├── Concourse_A
├── Concourse_B
├── Concourse_C
├── Cargo_Terminal
├── Control_Tower
├── Runways
├── Taxiways
├── Aircraft_Apron
├── Hangars
├── Roads
├── Landscaping
├── Interior_Furniture
├── Lighting
├── Signage
└── _LIBRARY
```

### Naming Convention
`ZONE_Element_Number` — e.g.:
- `TERM_Roof_Vault_01`
- `CONC_A_Gate_01_Bridge`
- `TOWER_Cab_Glass`
- `RWY_09L_27R_Surface`
- `MAT_Indigo_Deep`, `MAT_Amethyst_Royal`, `MAT_Gold_Champagne`

---

## 4. Brand Color Palette

| Material Name | Hex | Linear Roughness / Metal |
| :--- | :--- | :--- |
| `MAT_Indigo_Deep` | `#140A2E` | Satin architectural cladding (Roughness `0.38`, Metallic `0.25`) |
| `MAT_Amethyst_Royal` | `#3B1E7A` | Satin anodized / feature panel (Roughness `0.35`, Metallic `0.30`) |
| `MAT_Gold_Champagne` | `#D4AF37` | Brushed champagne gold metal (Roughness `0.26`, Metallic `0.90`) |
| `MAT_Limestone_Riyadh` | `#E6D9C3` | Warm Saudi limestone/travertine (Roughness `0.78`, Metallic `0.0`) |
| `MAT_Glass_Facade` | `#9EC4D9` | Low-iron solar architectural glass (Transmission `0.78`, Roughness `0.06`) |
| `MAT_Asphalt_Airfield` | `#2B2D33` | Weathered airfield asphalt (Roughness `0.85`, Metallic `0.0`) |
| `MAT_Concrete_Apron` | `#8F908C` | Concrete stand slab (Roughness `0.80`, Metallic `0.0`) |
| `MAT_Desert_Sand` | `#CBB18B` | Riyadh desert terrain (Roughness `0.95`, Metallic `0.0`) |

---

## 5. Development Phases

- [x] **Phase 0:** Environment check, architectural research (`VISUAL_REFERENCES.md`), and masterplan proposal.
- [ ] **Phase 1:** Master layout & scale blockout (`phase1_masterplan.py` → `.blend`, `.glb`, inspection renders).
- [ ] **Phase 2:** Main terminal monumental curved exterior, Najdi lattice overhangs, skylight coffers, and drop-off canopy.
- [ ] **Phase 3:** Detailed modular Concourses A, B, and C + all 24 gates & passenger boarding bridges.
- [ ] **Phase 4:** Cargo terminal, 90 m sculptural ATC tower, 3 clear-span hangars, parking decks, and viaduct roads.
- [ ] **Phase 5:** Runways, taxiways, aprons, ICAO markings, blast pads, and desert oasis landscaping.
- [ ] **Phase 6:** Detailed terminal interiors (departure hall, check-in islands, oasis atrium, lounges, gate holdrooms).
- [ ] **Phase 7:** Final PBR material polish, daylight & dusk/night lighting scenarios, high-mast apron lights, signage.
- [ ] **Phase 8:** Cleanup, instancing/optimization, polycount audit, and final showcase renders.
