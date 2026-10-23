"""Build seed-ready species records from IUCN + Wikipedia data.

Takes the curated roster below, fetches each species' IUCN assessment
(status, habitat, threats, conservation actions, countries) and its
English Wikipedia summary, downloads a Wikimedia Commons image, and
derives approximate range points from IUCN country codes.

Writes data/species_additions.json and image files into
app/static/images/species/.

    python build_species.py

IUCN fields are authoritative; the Wikipedia description/fun_fact are
editorial and carry a source URL for review.
"""

import json
import os
import re
import shutil
import subprocess
import time

import requests

from app.services.iucn import get_assessment, get_taxon

from species_pipeline import english_common_name, pick_assessment


OUTPUT_PATH = os.path.join("data", "species_additions.json")
ATTRIBUTION_PATH = os.path.join("data", "attribution.json")
CENTROIDS_PATH = os.path.join("data", "country_centroids.json")
IMAGE_DIR = os.path.join("app", "static", "images", "species")

# Per-image crop focus for photos whose subject sits away from the centre.
# Values are (x, y) in 0..1: 0 keeps the left/top edge, 1 the right/bottom.
# Unlisted images use a centre crop.
CROP_OVERRIDES = {
    "acinonyx_jubatus.jpg": (0.0, 0.5),
    "rhinopithecus_roxellana.jpg": (0.5, 0.1),
    "eudyptes_chrysocome.jpg": (0.5, 0.0),
    "rhinoplax_vigil.jpg": (0.5, 0.0),
    "balaeniceps_rex.jpg": (0.5, 0.0),
    "bos_mutus.jpg": (1.0, 1.0),
    "capra_walie.jpg": (0.5, 0.0),
    "choeropsis_liberiensis.jpg": (1.0, 0.5),
    "cyclura_lewisi.jpg": (0.88, 0.5),
    "dermochelys_coriacea.jpg": (0.0, 0.5),
    "felis_nigripes.jpg": (0.5, 0.3),
    "gazella_leptoceros.jpg": (1.0, 0.5),
    "gyps_coprotheres.jpg": (0.5, 0.0),
    "nilgiritragus_hylocrius.jpg": (0.0, 0.5),
    "pan_paniscus.jpg": (0.5, 0.0),
    "spheniscus_demersus.jpg": (0.5, 0.0),
    "spheniscus_humboldti.jpg": (0.5, 0.0),
}

# Source images that carry a white/transparent margin. The value is the
# number of pixels trimmed from every side before cropping to 5:4.
TRIM_OVERRIDES = {
    "geospiza_heliobates.jpg": 22,
}

# Wikipedia's lead image is not always framed for a 5:4 card. These Commons
# files replace the pageimage for species whose usual photo is too tightly
# cropped; credits still come from Commons metadata.
IMAGE_OVERRIDES = {
    "Gazella dorcas": (
        "Maroccan dorcas gazelle (Gazella dorcas massaesyla).jpg"
    ),
    "Pan troglodytes": (
        "013 Alpha male chimpanzee at Kibale forest National Park "
        "Photo by Giles Laurent.jpg"
    ),
    "Physeter macrocephalus": "Mother and baby sperm whale (cropped).jpg",
    "Platanista gangetica": "Ganges River Dolphin.jpg",
    "Inia geoffrensis": "Inia geoffrensis geoffrensis 62673186.jpg",
    "Mobula birostris": "Manta birostris-Thailand3.jpg",
    "Gorilla gorilla": (
        "Western lowland gorilla (Gorilla gorilla gorilla) closeup eating.jpg"
    ),
    "Manis javanica": "Trenggiling Sunda Sunda Pangolin Manis javanica.jpg",
    "Lontra felina": "Lfelina.jpg",
    "Leontopithecus rosalia": "Leontopithecus rosalia 4348421.jpg",
    "Tremarctos ornatus": "Tremarctos ornatus Maquipucuna.jpg",
    "Macrochelys temminckii": (
        "Alligator Snapping Turtle (Macrochelys temminckii) (35856633000).jpg"
    ),
    "Neophoca cinerea": "Neophoca cinerea.JPG",
    "Bos mutus": "Wild Yak at Eaglenest sanctuary.jpg",
    "Pristis pristis": "Sawfish by Forrest Samuels.jpg",
    "Manis pentadactyla": "Manis pentadactyla pentadactyla 131662828.jpg",
    "Vultur gryphus": "Andean condor (Vultur gryphus) male Farellones.jpg",
    "Chitra chitra": "Dudhwalive chitra.JPG",
    "Ursus thibetanus": "Asian Black Bear Ursus thibetanus by Dr. Raju Kasambe 01.jpg",
    "Somniosus microcephalus": "Greenland shark profile.jpg",
    "Cephalorhynchus hectori": "Cephalorhynchus hectori 98833054.jpg",
    "Eubalaena japonica": "Anim1122 - Flickr - NOAA Photo Library.jpg",
    "Carcharhinus longimanus": (
        "Tiburón oceánico (Carcharhinus longimanus), mar Rojo, "
        "Egipto, 2023-04-16, DD 37.jpg"
    ),
    "Acipenser gueldenstaedtii": (
        "Waxdick (Acipenser gueldenstaedtii).JPG"
    ),
    "Sphyrna lewini": "Scalloped hammerhead cocos.jpg",
    "Oryx dammah": "Oryx dammah 2.jpg",
    "Acipenser baerii": "Limoges aquarium 201708 3 (42047139105).jpg",
    "Ateles hybridus": "Ateles hybridus from Venezuela 2.jpg",
    "Phoebastria irrorata": (
        "Waved Albatross, walking, Española island, July 18, 2025.jpg"
    ),
    "Nannopterum harrisi": (
        "Flightless Cormorant on Fernandina Island.jpg"
    ),
    "Megadyptes antipodes": (
        "Pingüino de ojo amarillo (Megadyptes antipodes).jpg"
    ),
    "Romerolagus diazi": (
        "Romerolagus diazi 2018 (cropped).jpg"
    ),
    "Trichechus manatus": "Trichechus manatus, NOAA.jpg",
}

# Images that need the full frame preserved. These are fitted inside a
# blurred version of themselves rather than cover-cropped.
IMAGE_FIT_OVERRIDES = set()

# IUCN range is stored as country or state centroids, which works for
# terrestrial species but places wide-ranging marine species inland and
# misses island groupings. These curated points follow the main ocean
# basins (or island groups) instead.
LOCATION_OVERRIDES = {
    "Carcharodon carcharias": [
        ("North Atlantic", 38.0, -60.0),
        ("North Pacific", 33.0, -150.0),
        ("Southern Ocean", -45.0, 20.0),
        ("Indian Ocean", -25.0, 75.0),
    ],
    "Physeter macrocephalus": [
        ("North Pacific", 35.0, -160.0),
        ("North Atlantic", 38.0, -50.0),
        ("Southern Ocean", -55.0, 0.0),
        ("Indian Ocean", -20.0, 75.0),
    ],
    "Dugong dugon": [
        ("Indo-Pacific", 0.0, 120.0),
        ("Red Sea and Persian Gulf", 20.0, 45.0),
        ("Shark Bay, Australia", -25.5, 113.5),
        ("Western Indian Ocean", -12.0, 45.0),
    ],
    "Enhydra lutris": [
        ("Alaska", 58.0, -150.0),
        ("California", 36.5, -122.0),
        ("British Columbia", 52.0, -130.0),
        ("Kamchatka", 56.0, 160.0),
    ],
    "Dermochelys coriacea": [
        ("Atlantic Ocean", 25.0, -45.0),
        ("Pacific Ocean", 15.0, -140.0),
        ("Indian Ocean", -10.0, 80.0),
        ("Southern Ocean", -40.0, 30.0),
    ],
    "Odobenus rosmarus": [
        ("Canadian Arctic", 70.0, -100.0),
        ("Greenland and Svalbard", 76.0, -20.0),
        ("Alaska", 70.0, -150.0),
        ("Russian Arctic", 72.0, 90.0),
    ],
    "Balaenoptera physalus": [
        ("North Atlantic", 45.0, -40.0),
        ("North Pacific", 40.0, -150.0),
        ("Mediterranean Sea", 38.0, 15.0),
        ("Southern Ocean", -55.0, 0.0),
    ],
    "Eubalaena glacialis": [
        ("Nova Scotia", 44.0, -60.0),
        ("Gulf of Maine", 43.0, -68.5),
        ("Cape Cod", 41.5, -70.0),
        ("Southeastern United States", 31.0, -81.0),
    ],
    "Mobula birostris": [
        ("Indo-Pacific", 0.0, 120.0),
        ("Eastern Pacific", 10.0, -110.0),
        ("Atlantic Ocean", 10.0, -40.0),
        ("Red Sea", 18.0, 40.0),
    ],
    "Neomonachus schauinslandi": [
        ("Hawaiian Islands", 21.0, -157.0),
        ("Northwestern Hawaiian Islands", 26.0, -170.0),
    ],
    "Macrochelys temminckii": [
        ("Mississippi Valley", 35.0, -90.0),
        ("Gulf Coast", 30.5, -89.0),
        ("Florida", 28.5, -82.0),
    ],
    # Species whose range covers only part of a large country, where the
    # country centroid would land well outside the real distribution.
    "Ailuropoda melanoleuca": [
        ("Sichuan", 30.9, 103.0),
        ("Shaanxi", 33.7, 108.0),
        ("Gansu", 33.4, 104.5),
    ],
    "Phascolarctos cinereus": [
        ("Queensland", -24.0, 146.0),
        ("New South Wales", -32.0, 147.0),
        ("Victoria", -37.0, 145.0),
    ],
    "Setonix brachyurus": [
        ("Rottnest Island", -32.0, 115.5),
        ("Southwest Australia", -34.0, 116.0),
    ],
    "Capra walie": [
        ("Simien Mountains", 13.2, 38.1),
    ],
    "Macaca sylvanus": [
        ("Atlas Mountains, Morocco", 31.1, -7.9),
        ("Tell Atlas, Algeria", 36.5, 3.0),
        ("Gibraltar", 36.1, -5.4),
    ],
    "Amblyrhynchus cristatus": [
        ("Galápagos Islands", -0.6, -90.6),
    ],
    "Spheniscus mendiculus": [
        ("Galápagos Islands", -0.6, -90.6),
    ],
    "Spheniscus demersus": [
        ("Namibia", -25.0, 14.5),
        ("Western Cape", -33.0, 18.0),
        ("Algoa Bay", -33.8, 25.8),
    ],
    "Spheniscus humboldti": [
        ("Peru", -9.0, -78.0),
        ("Chile", -30.0, -71.5),
    ],
    "Monachus monachus": [
        ("Mediterranean Sea", 37.0, 18.0),
        ("Madeira", 32.7, -16.9),
        ("Cabo Blanco", 20.8, -17.0),
    ],
    "Lontra felina": [
        ("Chile", -33.0, -71.5),
        ("Peru", -9.0, -78.0),
    ],
    "Neophoca cinerea": [
        ("South Australia", -34.0, 137.5),
        ("Western Australia", -30.0, 115.0),
    ],
    "Arctocephalus galapagoensis": [
        ("Galápagos Islands", -0.6, -90.6),
    ],
    "Geospiza heliobates": [
        ("Isabela Island", -0.9, -91.0),
        ("Fernandina Island", -0.4, -91.6),
    ],
    "Cyclura lewisi": [
        ("Grand Cayman", 19.3, -81.2),
    ],
    "Zalophus wollebaeki": [
        ("Galápagos Islands", -0.6, -90.6),
        ("Ecuador (mainland)", -2.0, -80.5),
    ],
    "Cephalorhynchus hectori": [
        ("North Island", -40.5, 175.5),
        ("South Island", -43.5, 172.0),
    ],
    "Orcaella brevirostris": [
        ("Irrawaddy River", 20.0, 95.0),
        ("Mekong River", 12.0, 105.0),
        ("Mahakam River", 0.5, 117.0),
        ("Coastal Southeast Asia", 10.0, 110.0),
    ],
    "Pristis pristis": [
        ("Indo-Pacific coasts", 0.0, 115.0),
        ("West Africa", 5.0, 0.0),
        ("Amazon basin", -3.0, -60.0),
        ("Central America", 15.0, -85.0),
    ],
    "Cetorhinus maximus": [
        ("North Atlantic", 45.0, -30.0),
        ("North Pacific", 40.0, -150.0),
        ("Southern Ocean", -45.0, 20.0),
    ],
    "Sphyrna mokarran": [
        ("Western Atlantic", 25.0, -60.0),
        ("Eastern Atlantic", 5.0, -20.0),
        ("Indo-Pacific", -10.0, 80.0),
        ("Eastern Pacific", 10.0, -120.0),
    ],
    "Isurus oxyrinchus": [
        ("North Atlantic", 35.0, -50.0),
        ("South Atlantic", -30.0, -20.0),
        ("North Pacific", 30.0, -150.0),
        ("Indo-Pacific", -20.0, 100.0),
    ],
    "Carcharhinus longimanus": [
        ("North Atlantic", 25.0, -55.0),
        ("Indian Ocean", -10.0, 75.0),
        ("Western Pacific", 10.0, 150.0),
        ("Eastern Pacific", 5.0, -110.0),
    ],
    "Mobula mobular": [
        ("Mediterranean Sea", 36.0, 18.0),
        ("Eastern Atlantic", 15.0, -25.0),
        ("Western Atlantic", 10.0, -50.0),
    ],
    "Thunnus obesus": [
        ("Atlantic Ocean", 10.0, -35.0),
        ("Indian Ocean", -10.0, 75.0),
        ("Western Pacific", 5.0, 150.0),
        ("Eastern Pacific", 0.0, -110.0),
    ],
    "Sphyrna lewini": [
        ("Western Atlantic", 20.0, -70.0),
        ("Eastern Atlantic", 5.0, 0.0),
        ("Indo-Pacific", -15.0, 90.0),
        ("Eastern Pacific", 10.0, -110.0),
    ],
    "Somniosus microcephalus": [
        ("Canadian Arctic", 70.0, -90.0),
        ("Greenland", 72.0, -40.0),
        ("Iceland", 65.0, -18.0),
        ("Barents Sea", 72.0, 35.0),
    ],
    "Lamna nasus": [
        ("North Atlantic", 45.0, -40.0),
        ("South Atlantic", -40.0, -20.0),
        ("Southern Ocean", -50.0, 60.0),
        ("South Pacific", -45.0, -120.0),
    ],
    "Trichechus manatus": [
        ("Florida", 27.5, -81.5),
        ("Gulf of Mexico", 25.0, -90.0),
        ("Caribbean Sea", 15.0, -75.0),
        ("Brazil", -5.0, -45.0),
    ],
    "Eudyptes chrysocome": [
        ("Falkland Islands", -51.5, -59.0),
        ("Tierra del Fuego", -54.0, -68.0),
        ("Tristan da Cunha", -37.0, -12.0),
        ("Macquarie Island", -54.5, 158.8),
    ],
    "Eudyptes chrysolophus": [
        ("South Georgia", -54.4, -36.7),
        ("Kerguelen Islands", -49.0, 69.0),
        ("Macquarie Island", -54.5, 158.8),
        ("Crozet Islands", -46.4, 51.8),
    ],
    "Diomedea exulans": [
        ("South Georgia", -54.4, -36.7),
        ("Prince Edward Islands", -46.6, 37.9),
        ("Crozet Islands", -46.4, 51.8),
        ("Southern Ocean", -55.0, 0.0),
    ],
    "Phoebastria irrorata": [
        ("Española Island", -1.4, -89.7),
        ("Humboldt Current", -10.0, -80.0),
        ("Peru", -9.0, -78.0),
    ],
    "Puffinus mauretanicus": [
        ("Balearic Islands", 39.0, 2.5),
        ("Mediterranean Sea", 38.0, 10.0),
        ("Iberian Atlantic", 40.0, -9.0),
    ],
    "Otis tarda": [
        ("Iberian Peninsula", 40.0, -3.0),
        ("Central Europe", 47.0, 20.0),
        ("Central Asia", 45.0, 65.0),
        ("East Asia", 45.0, 105.0),
    ],
}

USER_AGENT = (
    "wildlife-compare-species-pipeline/1.0 "
    "(educational species dataset; python-requests)"
)

IUCN_DELAY = 0.6
WIKI_DELAY = 1.0

# Curated by hand: the game's biomes are an abstraction IUCN does not
# map to, so these are assigned deliberately rather than derived.
ROSTER = [
    ("Ailuropoda melanoleuca", "Forest"),
    ("Phascolarctos cinereus", "Forest"),
    ("Pan paniscus", "Forest"),
    ("Pan troglodytes", "Forest"),
    ("Okapia johnstoni", "Forest"),
    ("Elephas maximus", "Forest"),
    ("Cuon alpinus", "Forest"),
    ("Lynx pardinus", "Forest"),
    ("Panthera leo", "Grassland"),
    ("Acinonyx jubatus", "Grassland"),
    ("Giraffa camelopardalis", "Grassland"),
    ("Panthera uncia", "Grassland"),
    ("Loxodonta africana", "Grassland"),
    ("Felis nigripes", "Grassland"),
    ("Setonix brachyurus", "Grassland"),
    ("Carcharodon carcharias", "Ocean"),
    ("Enhydra lutris", "Ocean"),
    ("Dermochelys coriacea", "Ocean"),
    ("Odobenus rosmarus", "Ocean"),
    ("Hippopotamus amphibius", "Freshwater"),
    ("Gavialis gangeticus", "Freshwater"),
    ("Balaeniceps rex", "Freshwater"),
    ("Choeropsis liberiensis", "Freshwater"),
    ("Camelus ferus", "Desert"),
    ("Nanger dama", "Desert"),
    ("Gazella leptoceros", "Desert"),
    ("Gazella dorcas", "Desert"),
    ("Pongo pygmaeus", "Forest"),
    ("Gorilla gorilla", "Forest"),
    ("Manis javanica", "Forest"),
    ("Indri indri", "Forest"),
    ("Neomonachus schauinslandi", "Ocean"),
    ("Mustela nigripes", "Grassland"),
    ("Equus grevyi", "Grassland"),
    ("Bison bison", "Grassland"),
    ("Canis simensis", "Grassland"),
    ("Pteronura brasiliensis", "Freshwater"),
    ("Macrochelys temminckii", "Freshwater"),
    ("Crocodylus niloticus", "Freshwater"),
    ("Felis margarita", "Desert"),
    ("Capra nubiana", "Desert"),
    ("Equus hemionus", "Desert"),
    ("Capra walie", "Mountains"),
    ("Capra caucasica", "Mountains"),
    ("Nilgiritragus hylocrius", "Mountains"),
    ("Macaca sylvanus", "Mountains"),
    ("Tremarctos ornatus", "Mountains"),
    ("Leopardus jacobita", "Mountains"),
    ("Ammotragus lervia", "Mountains"),
    ("Ovis vignei", "Mountains"),
    ("Gyps coprotheres", "Mountains"),
    ("Neophron percnopterus", "Mountains"),
    ("Amblyrhynchus cristatus", "Coastal"),
    ("Spheniscus mendiculus", "Coastal"),
    ("Spheniscus demersus", "Coastal"),
    ("Spheniscus humboldti", "Coastal"),
    ("Monachus monachus", "Coastal"),
    ("Lontra felina", "Coastal"),
    ("Neophoca cinerea", "Coastal"),
    ("Arctocephalus galapagoensis", "Coastal"),
    ("Geospiza heliobates", "Coastal"),
    ("Cyclura lewisi", "Coastal"),
    ("Oryx dammah", "Desert"),
    ("Zalophus wollebaeki", "Coastal"),
    ("Equus zebra", "Grassland"),
    ("Tragelaphus buxtoni", "Mountains"),
    ("Bos mutus", "Mountains"),
    ("Cetorhinus maximus", "Ocean"),
    ("Rhinoplax vigil", "Forest"),

    # Batch 2: ten more species per biome (10 new per biome, 60 total).
    ("Pongo tapanuliensis", "Forest"),
    ("Nomascus leucogenys", "Forest"),
    ("Tapirus indicus", "Forest"),
    ("Dicerorhinus sumatrensis", "Forest"),
    ("Hylobates moloch", "Forest"),
    ("Ateles hybridus", "Forest"),
    ("Manis pentadactyla", "Forest"),
    ("Brachyteles arachnoides", "Forest"),
    ("Leontopithecus rosalia", "Forest"),
    ("Rhinopithecus roxellana", "Forest"),
    ("Sphyrna mokarran", "Ocean"),
    ("Rhinoceros unicornis", "Grassland"),
    ("Beatragus hunteri", "Grassland"),
    ("Ardeotis nigriceps", "Grassland"),
    ("Otis tarda", "Grassland"),
    ("Kobus megaceros", "Grassland"),
    ("Nanger soemmerringii", "Grassland"),
    ("Gazella subgutturosa", "Grassland"),
    ("Bos gaurus", "Grassland"),
    ("Rucervus eldii", "Grassland"),
    ("Crocodylus intermedius", "Freshwater"),
    ("Alligator sinensis", "Freshwater"),
    ("Chitra chitra", "Freshwater"),
    ("Equus africanus", "Desert"),
    ("Gazella cuvieri", "Desert"),
    ("Gazella marica", "Desert"),
    ("Centrochelys sulcata", "Desert"),
    ("Gopherus agassizii", "Desert"),
    ("Chlamydotis macqueenii", "Desert"),
    ("Chlamydotis undulata", "Desert"),
    ("Dipodomys ingens", "Desert"),
    ("Macrotis lagotis", "Desert"),
    ("Testudo kleinmanni", "Desert"),
    ("Budorcas taxicolor", "Mountains"),
    ("Moschus moschiferus", "Mountains"),
    ("Vultur gryphus", "Mountains"),
    ("Hippocamelus antisensis", "Mountains"),
    ("Capricornis sumatraensis", "Mountains"),
    ("Catreus wallichii", "Mountains"),
    ("Ursus thibetanus", "Mountains"),
    ("Tragopan blythii", "Mountains"),
    ("Megadyptes antipodes", "Coastal"),
    ("Nannopterum harrisi", "Coastal"),
    ("Larus audouinii", "Coastal"),
    ("Pterodroma cahow", "Coastal"),
    ("Trichechus manatus", "Coastal"),
    ("Eudyptes chrysocome", "Coastal"),
    ("Eudyptes chrysolophus", "Coastal"),
    ("Diomedea exulans", "Coastal"),
    ("Phoebastria irrorata", "Coastal"),
]

NAME_OVERRIDES = {
    "Carcharodon carcharias": "Great White Shark",
    "Tremarctos ornatus": "Spectacled Bear",
    "Pongo pygmaeus": "Bornean Orangutan",
    "Gorilla gorilla": "Western Lowland Gorilla",
    "Manis javanica": "Sunda Pangolin",
    "Indri indri": "Indri",
    "Balaenoptera physalus": "Fin Whale",
    "Eubalaena glacialis": "North Atlantic Right Whale",
    "Mobula birostris": "Giant Manta Ray",
    "Neomonachus schauinslandi": "Hawaiian Monk Seal",
    "Mustela nigripes": "Black-footed Ferret",
    "Equus grevyi": "Grevy's Zebra",
    "Bison bison": "American Bison",
    "Canis simensis": "Ethiopian Wolf",
    "Inia geoffrensis": "Amazon River Dolphin",
    "Pteronura brasiliensis": "Giant Otter",
    "Macrochelys temminckii": "Alligator Snapping Turtle",
    "Crocodylus niloticus": "Nile Crocodile",
    "Felis margarita": "Sand Cat",
    "Capra nubiana": "Nubian Ibex",
    "Equus hemionus": "Onager",
    "Capra caucasica": "West Caucasian Tur",
    "Ammotragus lervia": "Barbary Sheep",
    "Spheniscus mendiculus": "Galápagos Penguin",
    "Huso huso": "Beluga Sturgeon",
    "Scleropages formosus": "Asian Arowana"
}

# The game shows IUCN's raw lists, which are long and coded, so each new
# species' display fields are curated here into the same short, plain style
# as the hand-written seed data. Population combines an estimate with the
# IUCN population trend. Sources: IUCN assessment documentation and
# Wikipedia; figures are approximate.
SPECIES_OVERRIDES = {
    "Ailuropoda melanoleuca": {
        "region": "Central China",
        "population": "About 1,860 in the wild (increasing)",
        "threats": "Habitat loss, agriculture, and infrastructure development.",
        "habitat": "Temperate bamboo forests.",
        "conservation": "Reserves, habitat restoration, and captive breeding.",
        "fun_fact": "A newborn giant panda is only about the size of a stick of butter.",
    },
    "Phascolarctos cinereus": {
        "region": "Eastern Australia",
        "population": "Estimated 100,000–500,000 (decreasing)",
        "threats": "Habitat loss, bushfires, disease, and vehicle strikes.",
        "habitat": "Eucalyptus forests and woodlands.",
        "conservation": "Protected habitat, disease research, and bushfire recovery.",
        "fun_fact": "Koalas sleep up to 20 hours a day to save energy.",
    },
    "Pan paniscus": {
        "region": "Central Africa",
        "population": "15,000–20,000 mature individuals (decreasing)",
        "threats": "Habitat loss, poaching, and civil unrest.",
        "habitat": "Tropical rainforests.",
        "conservation": "Protected areas, anti-poaching patrols, and community programs.",
        "fun_fact": "Bonobos ease tensions with affection rather than aggression.",
    },
    "Pan troglodytes": {
        "region": "Equatorial Africa",
        "population": "170,000–300,000 (decreasing)",
        "threats": "Habitat loss, poaching, disease, and the bushmeat trade.",
        "habitat": "Rainforests, woodlands, and savannas.",
        "conservation": "Protected areas, anti-poaching, and disease monitoring.",
        "fun_fact": "Chimpanzees use tools such as stones and stems to find food.",
    },
    "Okapia johnstoni": {
        "region": "Central Africa",
        "population": "Estimated 10,000–15,000 (decreasing)",
        "threats": "Habitat loss, poaching, and mining.",
        "habitat": "Dense tropical rainforest.",
        "conservation": "Protected areas, anti-poaching, and captive breeding.",
        "fun_fact": "The okapi has striped legs like a zebra but is the giraffe's only living relative.",
    },
    "Elephas maximus": {
        "region": "South and Southeast Asia",
        "population": "48,000–52,000 in the wild (decreasing)",
        "threats": "Habitat loss, poaching, and human–elephant conflict.",
        "habitat": "Forests, grasslands, and shrublands.",
        "conservation": "Protected areas, wildlife corridors, and anti-poaching.",
        "fun_fact": "An Asian elephant's trunk contains over 40,000 muscles.",
    },
    "Cuon alpinus": {
        "region": "South and Southeast Asia",
        "population": "Fewer than 2,500 mature individuals (decreasing)",
        "threats": "Habitat loss, persecution, and declining prey.",
        "habitat": "Forests, grasslands, and mountains.",
        "conservation": "Protected areas and prey protection.",
        "fun_fact": "Dholes whistle to coordinate the pack, earning them the name 'whistling dog'.",
    },
    "Lynx pardinus": {
        "region": "Spain and Portugal",
        "population": "About 2,000 (increasing)",
        "threats": "Historical hunting, habitat loss, and declining rabbit prey.",
        "habitat": "Mediterranean scrubland and woodland.",
        "conservation": "Captive breeding, reintroduction, and rabbit recovery.",
        "fun_fact": "The Iberian lynx was once the world's rarest cat, down to just 94 animals.",
    },
    "Panthera leo": {
        "region": "Sub-Saharan Africa",
        "population": "Roughly 23,000–39,000 (decreasing)",
        "threats": "Habitat loss, human–wildlife conflict, and declining prey.",
        "habitat": "Savannas, grasslands, and dry woodlands.",
        "conservation": "Protected areas, anti-poaching, and conflict mitigation.",
        "fun_fact": "A lion's roar can be heard from up to 8 kilometres away.",
    },
    "Acinonyx jubatus": {
        "region": "Sub-Saharan Africa",
        "population": "About 6,500 mature individuals (decreasing)",
        "threats": "Habitat loss, human–wildlife conflict, and the illegal wildlife trade.",
        "habitat": "Open savannas, grasslands, and dry scrub.",
        "conservation": "Protected areas, anti-poaching, and trade regulation.",
        "fun_fact": "The cheetah is the fastest land animal, reaching speeds over 100 km/h.",
    },
    "Giraffa camelopardalis": {
        "region": "Sub-Saharan Africa",
        "population": "About 117,000 (decreasing)",
        "threats": "Habitat loss, poaching, and civil unrest.",
        "habitat": "Savannas and open woodlands.",
        "conservation": "Protected areas and anti-poaching.",
        "fun_fact": "A giraffe's neck has the same number of bones as a human's: seven.",
    },
    "Panthera uncia": {
        "region": "Central Asia",
        "population": "Fewer than 10,000 mature individuals (decreasing)",
        "threats": "Poaching, retaliation for livestock predation, and habitat loss.",
        "habitat": "High mountain cliffs and alpine scrub.",
        "conservation": "Protected areas, monitoring, and community programs.",
        "fun_fact": "A snow leopard can leap up to nine metres in a single bound.",
    },
    "Loxodonta africana": {
        "region": "Sub-Saharan Africa",
        "population": "About 350,000–400,000 (decreasing)",
        "threats": "Poaching, habitat loss, and human–elephant conflict.",
        "habitat": "Savannas, grasslands, and wetlands.",
        "conservation": "Protected areas, anti-poaching, and corridor protection.",
        "fun_fact": "Elephants communicate through low rumbles that travel through the ground.",
    },
    "Felis nigripes": {
        "region": "Southern Africa",
        "population": "Fewer than 10,000 (decreasing)",
        "threats": "Habitat degradation, persecution, and road deaths.",
        "habitat": "Dry savannas, grasslands, and deserts.",
        "conservation": "Protected areas and captive breeding.",
        "fun_fact": "The black-footed cat is one of the smallest wild cats but one of the deadliest hunters.",
    },
    "Setonix brachyurus": {
        "region": "Southwestern Australia",
        "population": "About 7,500–15,000 (decreasing)",
        "threats": "Habitat loss, introduced predators, and drought.",
        "habitat": "Temperate forests and coastal scrub.",
        "conservation": "Predator control and protected reserves.",
        "fun_fact": "The quokka is often called the world's happiest animal for its friendly 'smile'.",
    },
    "Carcharodon carcharias": {
        "region": "Oceans worldwide",
        "population": "Unknown; regional counts only (decreasing)",
        "threats": "Fishing, bycatch, and persecution.",
        "habitat": "Coastal and open ocean waters.",
        "conservation": "Fishing limits, trade regulation, and protected areas.",
        "fun_fact": "Great white sharks can sense the tiny electrical fields given off by prey.",
    },
    "Enhydra lutris": {
        "region": "North Pacific coast",
        "population": "About 100,000–150,000 (decreasing)",
        "threats": "Oil spills, fishing gear, and historical hunting.",
        "habitat": "Coastal kelp forests and nearshore waters.",
        "conservation": "Reintroduction, protected areas, and oil-spill response.",
        "fun_fact": "Sea otters hold hands while sleeping so they don't drift apart.",
    },
    "Dermochelys coriacea": {
        "region": "Oceans worldwide",
        "population": "About 34,000–36,000 nesting females (decreasing)",
        "threats": "Bycatch, egg harvesting, and coastal development.",
        "habitat": "Open oceans and tropical nesting beaches.",
        "conservation": "Nest protection, bycatch reduction, and protected areas.",
        "fun_fact": "The leatherback is the largest turtle on Earth and can dive deeper than most whales.",
    },
    "Odobenus rosmarus": {
        "region": "Arctic coasts",
        "population": "About 225,000 (unknown)",
        "threats": "Climate change, hunting, and industrial disturbance.",
        "habitat": "Arctic sea ice and shallow coasts.",
        "conservation": "Harvest management and protected areas.",
        "fun_fact": "A walrus uses its tusks to haul its heavy body onto the ice.",
    },
    "Hippopotamus amphibius": {
        "region": "Sub-Saharan Africa",
        "population": "115,000–130,000 (stable)",
        "threats": "Habitat loss, poaching, and drought.",
        "habitat": "Rivers, lakes, and wetlands.",
        "conservation": "Protected areas and habitat protection.",
        "fun_fact": "Hippos can hold their breath for about five minutes underwater.",
    },
    "Gavialis gangeticus": {
        "region": "Northern India and Nepal",
        "population": "About 650 mature adults (increasing)",
        "threats": "Fishing nets, habitat loss, and river development.",
        "habitat": "Large freshwater rivers.",
        "conservation": "Captive breeding, reintroduction, and river protection.",
        "fun_fact": "A male gharial grows a bulbous growth on its snout that helps it produce a buzzing call.",
    },
    "Balaeniceps rex": {
        "region": "Central and eastern Africa",
        "population": "3,300–5,300 mature individuals (decreasing)",
        "threats": "Habitat loss, hunting, and disturbance.",
        "habitat": "Freshwater swamps and marshes.",
        "conservation": "Protected wetlands and awareness programs.",
        "fun_fact": "The shoebill clatters its bill to make loud, machine-gun-like sounds.",
    },
    "Choeropsis liberiensis": {
        "region": "West Africa",
        "population": "Fewer than 2,500 in the wild (decreasing)",
        "threats": "Habitat loss, poaching, and civil unrest.",
        "habitat": "Forest rivers, swamps, and marshes.",
        "conservation": "Protected areas, captive breeding, and anti-poaching.",
        "fun_fact": "The pygmy hippo is far smaller than the common hippo and much more secretive.",
    },
    "Camelus ferus": {
        "region": "Gobi and Taklamakan deserts",
        "population": "About 950 in the wild (decreasing)",
        "threats": "Hunting, habitat loss, and drought.",
        "habitat": "Deserts and arid steppes.",
        "conservation": "Protected reserves and captive breeding.",
        "fun_fact": "The wild Bactrian camel can drink salty water that other animals cannot.",
    },
    "Nanger dama": {
        "region": "Sahara and Sahel",
        "population": "Fewer than 200 mature individuals (decreasing)",
        "threats": "Hunting and habitat loss.",
        "habitat": "Sahara and Sahel deserts and dry savanna.",
        "conservation": "Captive breeding, reintroduction, and protected areas.",
        "fun_fact": "The dama gazelle is one of the world's rarest antelopes.",
    },
    "Gazella leptoceros": {
        "region": "North Africa",
        "population": "A few hundred (decreasing)",
        "threats": "Hunting, drought, and overgrazing.",
        "habitat": "Hot sandy deserts.",
        "conservation": "Protected areas and captive breeding.",
        "fun_fact": "The slender-horned gazelle's pale coat blends into the sun-lit desert.",
    },
    "Gazella dorcas": {
        "region": "North Africa and Arabia",
        "population": "Tens of thousands (decreasing)",
        "threats": "Hunting, overgrazing, and drought.",
        "habitat": "Deserts, grasslands, and dry shrubland.",
        "conservation": "Protected areas, reintroduction, and hunting controls.",
        "fun_fact": "The dorcas gazelle can survive without drinking, getting water only from plants.",
    },
    "Pongo pygmaeus": {
        "region": "Borneo",
        "population": "About 104,700 (decreasing)",
        "threats": "Habitat loss, logging, palm oil plantations, and hunting.",
        "habitat": "Tropical rainforests.",
        "conservation": "Protected forests, rehabilitation centres, and anti-poaching patrols.",
        "fun_fact": "Orangutans build a fresh nest of leaves and branches in the trees every night.",
    },
    "Gorilla gorilla": {
        "region": "Central and West Africa",
        "population": "About 300,000 (decreasing)",
        "threats": "Hunting, habitat loss, and disease such as Ebola.",
        "habitat": "Central African rainforests.",
        "conservation": "Protected areas, anti-poaching, and disease monitoring.",
        "fun_fact": "It is the smallest of the gorilla subspecies but by far the most numerous.",
    },
    "Manis javanica": {
        "region": "Southeast Asia",
        "population": "Unknown (decreasing)",
        "threats": "Hunting for scales and meat, and habitat loss.",
        "habitat": "Forests and plantations.",
        "conservation": "Protected status, enforcement, and rescue centres.",
        "fun_fact": "It is the only mammal covered in hard keratin scales.",
    },
    "Indri indri": {
        "region": "Madagascar",
        "population": "Fewer than 10,000 (decreasing)",
        "threats": "Habitat loss, slash-and-burn farming, and hunting.",
        "habitat": "Eastern Madagascar rainforests.",
        "conservation": "Protected areas and community forest management.",
        "fun_fact": "The indri is the largest living lemur and sings duets with its family.",
    },
    "Neomonachus schauinslandi": {
        "region": "Hawaiian Islands",
        "population": "About 1,600 (increasing)",
        "threats": "Food scarcity, entanglement, disease, and human disturbance.",
        "habitat": "Tropical reefs and beaches of Hawaii.",
        "conservation": "Protected areas, disentanglement, and vaccination programs.",
        "fun_fact": "It is one of the world's most endangered seals and is native only to Hawaii.",
    },
    "Mustela nigripes": {
        "region": "North American prairies",
        "population": "About 350 in the wild (increasing)",
        "threats": "Habitat loss, disease, and loss of prairie dogs.",
        "habitat": "North American grasslands and prairies.",
        "conservation": "Captive breeding, reintroduction, and plague management.",
        "fun_fact": "It was thought extinct until a small colony was found in Wyoming in 1981.",
    },
    "Equus grevyi": {
        "region": "Ethiopia and Kenya",
        "population": "Fewer than 2,000 mature individuals (decreasing)",
        "threats": "Habitat loss, hunting, and competition with livestock.",
        "habitat": "Semi-arid grasslands and scrublands.",
        "conservation": "Protected areas, community conservancies, and monitoring.",
        "fun_fact": "It is the largest wild horse, with narrow stripes and big rounded ears.",
    },
    "Bison bison": {
        "region": "North America",
        "population": "About 31,000 in conservation herds (stable)",
        "threats": "Habitat loss, disease, and low genetic diversity.",
        "habitat": "Prairies and grasslands.",
        "conservation": "Protected herds, range restoration, and disease management.",
        "fun_fact": "Bison once numbered in the tens of millions before near-extinction.",
    },
    "Canis simensis": {
        "region": "Ethiopian Highlands",
        "population": "Fewer than 500 mature individuals (decreasing)",
        "threats": "Habitat loss, disease, and human expansion.",
        "habitat": "Afroalpine grasslands and moorlands.",
        "conservation": "Vaccination programs, protected areas, and monitoring.",
        "fun_fact": "It is the world's rarest canid and hunts rodents on foot.",
    },
    "Pteronura brasiliensis": {
        "region": "Amazon, Orinoco, and Pantanal",
        "population": "Unknown (decreasing)",
        "threats": "Poaching, habitat loss, and gold-mining pollution.",
        "habitat": "Rivers, lakes, and wetlands.",
        "conservation": "Protected areas, anti-poaching, and ecotourism.",
        "fun_fact": "It is the longest otter, growing up to 1.8 metres from head to tail.",
    },
    "Macrochelys temminckii": {
        "region": "Southeastern United States",
        "population": "Unknown (decreasing)",
        "threats": "Harvesting for food, habitat loss, and bycatch.",
        "habitat": "Rivers, swamps, and canals.",
        "conservation": "Harvest bans, protected areas, and captive breeding.",
        "fun_fact": "It has a worm-like lure on its tongue to attract fish.",
    },
    "Crocodylus niloticus": {
        "region": "Sub-Saharan Africa",
        "population": "Unknown (stable)",
        "threats": "Habitat loss, hunting, and conflict with people.",
        "habitat": "Rivers, lakes, and wetlands.",
        "conservation": "Protected areas, sustainable-use programs, and monitoring.",
        "fun_fact": "It has one of the strongest bite forces of any living animal.",
    },
    "Felis margarita": {
        "region": "North Africa and the Middle East",
        "population": "About 27,000 mature individuals (unknown)",
        "threats": "Habitat loss, hunting, and feral predators.",
        "habitat": "Sandy and stony deserts.",
        "conservation": "Protected areas and monitoring.",
        "fun_fact": "It is the only cat that lives mainly in true deserts and can survive without drinking.",
    },
    "Capra nubiana": {
        "region": "Middle East and northeastern Africa",
        "population": "Unknown (decreasing)",
        "threats": "Hunting, habitat loss, and competition with livestock.",
        "habitat": "Desert mountains and cliffs.",
        "conservation": "Protected areas, hunting bans, and reintroduction.",
        "fun_fact": "It can scale near-vertical cliff faces to reach salt deposits.",
    },
    "Equus hemionus": {
        "region": "Central Asia",
        "population": "About 55,000 (unknown)",
        "threats": "Hunting, habitat loss, and competition with livestock.",
        "habitat": "Deserts and semi-deserts.",
        "conservation": "Protected areas and anti-poaching.",
        "fun_fact": "Also known as the khulan, it can run long distances in extreme heat.",
    },
    "Capra walie": {
        "region": "Ethiopian Highlands",
        "population": "About 500 (increasing)",
        "threats": "Habitat loss, hunting, and competition with livestock.",
        "habitat": "High-altitude cliffs and grassland in the Simien Mountains.",
        "conservation": "Protected areas, anti-poaching, and community work.",
        "fun_fact": "Found only in the Simien Mountains, it may be Africa's rarest goat.",
    },
    "Capra caucasica": {
        "region": "Caucasus Mountains",
        "population": "About 3,500–5,000 (decreasing)",
        "threats": "Poaching and habitat loss from livestock grazing.",
        "habitat": "Steep forested and rocky mountain slopes.",
        "conservation": "Protected areas and hunting regulation.",
        "fun_fact": "Males carry heavy, ridged horns that sweep back over the neck.",
    },
    "Nilgiritragus hylocrius": {
        "region": "Western Ghats, India",
        "population": "About 3,000 (decreasing)",
        "threats": "Habitat loss, disease from livestock, and poaching.",
        "habitat": "High-altitude grasslands and rocky cliffs.",
        "conservation": "Protected areas and anti-poaching patrols.",
        "fun_fact": "It is the state animal of Tamil Nadu and lives only in the Western Ghats.",
    },
    "Macaca sylvanus": {
        "region": "Atlas Mountains, North Africa",
        "population": "About 6,000–8,000 (decreasing)",
        "threats": "Habitat loss, capture for trade, and persecution.",
        "habitat": "Cedar and oak forests and rocky cliffs.",
        "conservation": "Protected areas and reintroduction programmes.",
        "fun_fact": "The only wild monkey in Europe, at Gibraltar, and the only tail-less macaque.",
    },
    "Tremarctos ornatus": {
        "region": "Andes of South America",
        "population": "Decreasing (IUCN)",
        "threats": "Habitat loss, hunting, and conflict with farmers.",
        "habitat": "Andean cloud forests, paramo grassland and dry scrub.",
        "conservation": "Protected areas, anti-poaching patrols and education programmes.",
        "fun_fact": "The only bear native to South America and the last surviving short-faced bear.",
    },
    "Leopardus jacobita": {
        "region": "High Andes",
        "population": "Fewer than 2,500 mature individuals (decreasing)",
        "threats": "Habitat loss, hunting, and poisoning of its rodent prey.",
        "habitat": "Rocky, arid mountain slopes above the tree line.",
        "conservation": "Protected areas and camera-trap monitoring.",
        "fun_fact": "One of the world's least-known cats, it is revered in Andean folklore.",
    },
    "Ammotragus lervia": {
        "region": "Mountains of the Sahara",
        "population": "About 5,000–10,000 (decreasing)",
        "threats": "Hunting, habitat loss, and competition with livestock.",
        "habitat": "Arid mountains, cliffs, and rocky desert.",
        "conservation": "Protected areas and hunting controls.",
        "fun_fact": "Despite its name, it is more closely related to goats than to sheep.",
    },
    "Ovis vignei": {
        "region": "Central and South Asian mountains",
        "population": "About 10,000–15,000 (decreasing)",
        "threats": "Poaching, habitat loss, and disease from livestock.",
        "habitat": "Open mountains, foothills, and steppe.",
        "conservation": "Protected areas and regulated trophy hunting.",
        "fun_fact": "It is one of the wild ancestors of modern domestic sheep.",
    },
    "Gyps coprotheres": {
        "region": "Southern Africa",
        "population": "About 9,600–12,800 (decreasing)",
        "threats": "Poisoning, power-line collisions, and loss of food.",
        "habitat": "Cliffs and open savanna and grassland.",
        "conservation": "Protected nesting colonies and anti-poisoning campaigns.",
        "fun_fact": "It nests in large cliff colonies and can spot a carcass from kilometres away.",
    },
    "Neophron percnopterus": {
        "region": "Southern Europe, Africa, and South Asia",
        "population": "About 12,000–38,000 (decreasing)",
        "threats": "Poisoning, electrocution, and loss of food sources.",
        "habitat": "Warm mountains, cliffs, and open country.",
        "conservation": "Protected areas, safe power lines, and feeding stations.",
        "fun_fact": "It cracks open eggs by throwing stones at them with its beak.",
    },
    "Amblyrhynchus cristatus": {
        "region": "Galápagos Islands",
        "population": "About 50,000–100,000 (decreasing)",
        "threats": "Introduced predators, disease, and climate change.",
        "habitat": "Rocky shores and coastal waters.",
        "conservation": "Park management and invasive-species control.",
        "fun_fact": "The only lizard that regularly forages in the sea, diving for algae.",
    },
    "Spheniscus mendiculus": {
        "region": "Galápagos Islands",
        "population": "About 1,200 (decreasing)",
        "threats": "Climate change, oil spills, and introduced predators.",
        "habitat": "Rocky coastal shores and nearby cool waters.",
        "conservation": "Strict park protection and monitoring.",
        "fun_fact": "It is the only penguin found north of the equator.",
    },
    "Spheniscus demersus": {
        "region": "Coast of southern Africa",
        "population": "About 30,000–40,000 mature individuals (decreasing)",
        "threats": "Overfishing, oil spills, and habitat loss.",
        "habitat": "Rocky and sandy coastal shores and islands.",
        "conservation": "Protected islands, fishing restrictions, and rescue programmes.",
        "fun_fact": "Its donkey-like bray earned it the nickname 'jackass penguin'.",
    },
    "Spheniscus humboldti": {
        "region": "Pacific coast of Peru and Chile",
        "population": "About 32,000 (decreasing)",
        "threats": "Overfishing, bycatch, and disturbance of nesting sites.",
        "habitat": "Rocky coastal shores and cool, nutrient-rich waters.",
        "conservation": "Protected reserves and fishing controls.",
        "fun_fact": "It feeds in the cold, rich Humboldt Current along the Pacific coast.",
    },
    "Monachus monachus": {
        "region": "Mediterranean and nearby Atlantic",
        "population": "About 700 (increasing)",
        "threats": "Habitat disturbance, fishing bycatch, and pollution.",
        "habitat": "Sea caves and rocky coasts.",
        "conservation": "Marine protected areas and cave protection.",
        "fun_fact": "One of the world's rarest seals, it shelters and raises pups in sea caves.",
    },
    "Lontra felina": {
        "region": "Pacific coast of Peru and Chile",
        "population": "About 1,000–3,000 (decreasing)",
        "threats": "Hunting, habitat loss, and pollution.",
        "habitat": "Rocky shores and kelp beds.",
        "conservation": "Protected areas and hunting bans.",
        "fun_fact": "The smallest marine mammal, it is equally at home on land and in the surf.",
    },
    "Neophoca cinerea": {
        "region": "Southern Australia",
        "population": "About 6,500 (decreasing)",
        "threats": "Bycatch, disease, and human disturbance.",
        "habitat": "Sandy and rocky beaches and offshore islands.",
        "conservation": "Protected breeding colonies and fishing controls.",
        "fun_fact": "It has an unusually long, 17–18 month breeding cycle.",
    },
    "Arctocephalus galapagoensis": {
        "region": "Galápagos Islands",
        "population": "About 15,000–20,000 (decreasing)",
        "threats": "Climate change, disease, and introduced predators.",
        "habitat": "Rocky shores and coastal waters.",
        "conservation": "Park management and monitoring.",
        "fun_fact": "The only fur seal that lives in the tropics, it hunts at night to stay cool.",
    },
    "Geospiza heliobates": {
        "region": "Galápagos Islands",
        "population": "About 100 (decreasing)",
        "threats": "Parasitic flies, introduced predators, and habitat loss.",
        "habitat": "Coastal mangroves.",
        "conservation": "Invasive-species control and captive breeding.",
        "fun_fact": "It uses cactus spines and twigs as tools to prise insects from wood.",
    },
    "Cyclura lewisi": {
        "region": "Grand Cayman",
        "population": "About 1,000 (increasing)",
        "threats": "Habitat loss, vehicle strikes, and introduced predators.",
        "habitat": "Dry coastal shrubland and rocky areas.",
        "conservation": "Breeding programmes and protected reserves.",
        "fun_fact": "Once down to a few dozen animals, it can live for more than 60 years.",
    },
    "Oryx dammah": {
        "region": "North Africa (reintroduced in Chad and Niger)",
        "population": "About 600 in the wild (increasing)",
        "threats": "Historical overhunting and habitat loss; now small numbers and drought.",
        "habitat": "Arid grassland, steppe and desert.",
        "conservation": "Reintroduced from captive herds after going extinct in the wild in the 1990s.",
        "fun_fact": "Its long curved horns gave it the name 'scimitar', after the sword, and it can go without drinking for long periods.",
    },
    "Zalophus wollebaeki": {
        "region": "Galápagos Islands, Ecuador",
        "population": "About 20,000–30,000 (decreasing)",
        "threats": "El Niño events, disease, fisheries bycatch and human disturbance.",
        "habitat": "Rocky and sandy shorelines of the Galápagos Islands.",
        "conservation": "Fully protected within the Galápagos Marine Reserve.",
        "fun_fact": "Males can hold their breath for over 20 minutes and dive deeper than 300 m.",
    },
    "Equus zebra": {
        "region": "South Africa and Namibia",
        "population": "About 30,000 (increasing)",
        "threats": "Historical hunting, habitat loss and competition with livestock.",
        "habitat": "Mountain slopes, grassland and dry shrubland.",
        "conservation": "Protected areas and reintroductions; numbers are recovering.",
        "fun_fact": "It has a dewlap, a hanging fold of skin on the throat, unique among zebras.",
    },
    "Tragelaphus buxtoni": {
        "region": "Highlands of Ethiopia",
        "population": "About 4,000 (decreasing)",
        "threats": "Habitat loss to farmland and grazing, and hunting.",
        "habitat": "High-altitude woodland, grassland and scrub.",
        "conservation": "Protected areas such as the Bale Mountains National Park.",
        "fun_fact": "Unknown to science until 1910, it is one of Africa's rarest antelopes.",
    },
    "Bos mutus": {
        "region": "Tibetan Plateau",
        "population": "About 10,000–20,000 (decreasing)",
        "threats": "Hunting, and competition and interbreeding with domestic yak.",
        "habitat": "Cold desert and high-altitude grassland.",
        "conservation": "Protected areas across the Tibetan Plateau.",
        "fun_fact": "It can live above 5,000 m and its thick coat insulates against extreme cold.",
    },
    "Cetorhinus maximus": {
        "region": "Temperate oceans worldwide",
        "population": "Declining (IUCN)",
        "threats": "Targeted fishing for fins and oil, bycatch and ship strikes.",
        "habitat": "Temperate coastal and open-ocean waters.",
        "conservation": "International trade controls and regional fishing restrictions.",
        "fun_fact": "The second-largest fish, it is a harmless filter feeder that can exceed 10 m in length.",
    },
    "Rhinoplax vigil": {
        "region": "Southeast Asia",
        "population": "Declining (IUCN)",
        "threats": "Poaching for its solid casque and forest loss.",
        "habitat": "Lowland and hill rainforest.",
        "conservation": "International trade ban and protected reserves.",
        "fun_fact": "Its solid casque is prized as 'red ivory', and its call ends in a loud cackle.",
    },
    "Pongo tapanuliensis": {
        "region": "Northern Sumatra, Indonesia",
        "population": "About 800 (decreasing)",
        "threats": "Habitat loss, hunting, and a planned hydropower dam.",
        "habitat": "Montane rainforest.",
        "conservation": "Protected forest and anti-poaching patrols.",
        "fun_fact": "Described in 2017, it is the most endangered great ape.",
    },
    "Nomascus leucogenys": {
        "region": "Laos, Vietnam, and China",
        "population": "Fewer than 2,000 (decreasing)",
        "threats": "Hunting and habitat loss.",
        "habitat": "Tropical evergreen and mixed forest.",
        "conservation": "Protected areas and anti-poaching patrols.",
        "fun_fact": "Mated pairs sing coordinated duets that carry over a kilometre.",
    },
    "Tapirus indicus": {
        "region": "Southeast Asia",
        "population": "Fewer than 2,500 mature individuals (decreasing)",
        "threats": "Habitat loss, hunting, and road traffic.",
        "habitat": "Tropical rainforest and swamps.",
        "conservation": "Protected areas and captive breeding.",
        "fun_fact": "Its black-and-white coat makes it look like a moving shadow.",
    },
    "Dicerorhinus sumatrensis": {
        "region": "Sumatra and Borneo",
        "population": "Fewer than 80 (decreasing)",
        "threats": "Poaching for its horn and habitat loss.",
        "habitat": "Dense tropical rainforest.",
        "conservation": "Intensive protection and rhino sanctuaries.",
        "fun_fact": "It is the smallest rhino and the only one with two horns and reddish hair.",
    },
    "Hylobates moloch": {
        "region": "Java, Indonesia",
        "population": "About 2,000–4,000 (decreasing)",
        "threats": "Habitat loss and the illegal pet trade.",
        "habitat": "Tropical rainforest.",
        "conservation": "Protected areas and rehabilitation centres.",
        "fun_fact": "Its loud, melodic calls ring out at dawn across the Javan rainforest.",
    },
    "Ateles hybridus": {
        "region": "Colombia and Venezuela",
        "population": "Declining (IUCN)",
        "threats": "Habitat loss, hunting, and the pet trade.",
        "habitat": "Lowland and montane rainforest.",
        "conservation": "Protected areas and trade regulation.",
        "fun_fact": "It hangs by its tail, which has a hairless, gripping tip like a fifth limb.",
    },
    "Manis pentadactyla": {
        "region": "Southern China and Southeast Asia",
        "population": "Declining (IUCN)",
        "threats": "Poaching for scales and meat and habitat loss.",
        "habitat": "Forests, grasslands, and agricultural land.",
        "conservation": "International trade ban and protected areas.",
        "fun_fact": "It is the only mammal with scales, which it licks clean of ants.",
    },
    "Brachyteles arachnoides": {
        "region": "Brazil",
        "population": "About 1,000 (decreasing)",
        "threats": "Habitat loss and hunting.",
        "habitat": "Atlantic Forest.",
        "conservation": "Protected reserves and reforestation.",
        "fun_fact": "Also called the woolly spider monkey, it is the largest monkey in the Americas.",
    },
    "Leontopithecus rosalia": {
        "region": "Brazil",
        "population": "About 3,200 in the wild (increasing)",
        "threats": "Habitat loss and the pet trade.",
        "habitat": "Atlantic coastal forest.",
        "conservation": "Captive breeding, reintroduction, and forest corridors.",
        "fun_fact": "Its silky mane is brightest in sunlight and can flare like a lion's.",
    },
    "Rhinopithecus roxellana": {
        "region": "Central China",
        "population": "About 15,000 (decreasing)",
        "threats": "Habitat loss, tourism, and hunting.",
        "habitat": "Temperate and high-mountain forests.",
        "conservation": "Protected areas and reforestation.",
        "fun_fact": "Its upturned nose lets it huddle face-down for warmth in deep snow.",
    },
    "Sphyrna mokarran": {
        "region": "Tropical and warm-temperate oceans worldwide",
        "population": "Declining (IUCN)",
        "threats": "Finning, overfishing, and bycatch.",
        "habitat": "Coastal and open tropical seas.",
        "conservation": "International trade controls and fishing bans.",
        "fun_fact": "Its broad head acts like a wing, giving extra lift and a wide field of smell.",
    },
    "Rhinoceros unicornis": {
        "region": "India and Nepal",
        "population": "About 4,000 (increasing)",
        "threats": "Poaching, habitat loss, and flooding.",
        "habitat": "Riverine grasslands and wetlands.",
        "conservation": "Protected areas and anti-poaching patrols.",
        "fun_fact": "Its armour-like skin folds make it look ancient, and it is a strong swimmer.",
    },
    "Beatragus hunteri": {
        "region": "Kenya and Somalia",
        "population": "About 500 (decreasing)",
        "threats": "Habitat loss, disease, and predation.",
        "habitat": "Semi-arid grassland and savanna.",
        "conservation": "Protected areas and community conservancies.",
        "fun_fact": "It is called the 'four-eyed antelope' for the scent glands beneath its eyes.",
    },
    "Ardeotis nigriceps": {
        "region": "India",
        "population": "Fewer than 150 (decreasing)",
        "threats": "Habitat loss, hunting, and power lines.",
        "habitat": "Dry grasslands and scrub.",
        "conservation": "Protected grasslands and power-line markings.",
        "fun_fact": "Among the heaviest flying birds, it is a poor flier that runs to escape danger.",
    },
    "Otis tarda": {
        "region": "Eurasia",
        "population": "Declining (IUCN)",
        "threats": "Habitat loss, agriculture, and hunting.",
        "habitat": "Open steppe and farmland.",
        "conservation": "Protected areas and agri-environment schemes.",
        "fun_fact": "It is one of the heaviest flying birds, with males reaching 16 kg.",
    },
    "Kobus megaceros": {
        "region": "South Sudan and Ethiopia",
        "population": "About 30,000–40,000 (decreasing)",
        "threats": "Hunting, habitat loss, and civil unrest.",
        "habitat": "Marshes and floodplain grasslands.",
        "conservation": "Protected swamps and community protection.",
        "fun_fact": "Males sport long, curved horns and kneel in the shallows to graze.",
    },
    "Nanger soemmerringii": {
        "region": "Horn of Africa",
        "population": "Declining (IUCN)",
        "threats": "Hunting and habitat loss.",
        "habitat": "Semi-desert grassland and scrub.",
        "conservation": "Protected areas and hunting regulation.",
        "fun_fact": "It has unusually long legs and a heavily built head for a gazelle.",
    },
    "Gazella subgutturosa": {
        "region": "Central Asia and the Middle East",
        "population": "Declining (IUCN)",
        "threats": "Poaching and habitat loss.",
        "habitat": "Deserts, steppes, and semi-desert.",
        "conservation": "Protected areas and anti-poaching patrols.",
        "fun_fact": "Males develop a goitre-like throat swelling during the breeding season.",
    },
    "Bos gaurus": {
        "region": "South and Southeast Asia",
        "population": "Declining (IUCN)",
        "threats": "Habitat loss, hunting, and disease.",
        "habitat": "Evergreen and deciduous forests.",
        "conservation": "Protected areas and disease control.",
        "fun_fact": "It is the largest wild cattle, with bulls standing nearly two metres at the shoulder.",
    },
    "Rucervus eldii": {
        "region": "Northeast India and Southeast Asia",
        "population": "Declining (IUCN)",
        "threats": "Habitat loss, hunting, and human disturbance.",
        "habitat": "Marshy plains and open woodland.",
        "conservation": "Protected areas and translocation.",
        "fun_fact": "Its antlers bend back in a bow shape, giving it the name 'brow-antlered deer'.",
    },
    "Crocodylus intermedius": {
        "region": "Orinoco River basin, Venezuela and Colombia",
        "population": "Fewer than 1,500 (increasing)",
        "threats": "Hunting for skins and habitat loss.",
        "habitat": "Rivers, lagoons, and flooded plains.",
        "conservation": "Captive breeding and reintroduction.",
        "fun_fact": "It is among the largest crocodiles, and males can exceed five metres.",
    },
    "Alligator sinensis": {
        "region": "Lower Yangtze River, China",
        "population": "Fewer than 150 in the wild (increasing)",
        "threats": "Habitat loss, persecution, and pesticides.",
        "habitat": "Rivers, ponds, and marshes.",
        "conservation": "Reserves, captive breeding, and reintroduction.",
        "fun_fact": "One of the smallest crocodilians, it is one of only two alligator species.",
    },
    "Chitra chitra": {
        "region": "Southeast Asia",
        "population": "Declining (IUCN)",
        "threats": "Egg collection, hunting, and habitat loss.",
        "habitat": "Sandy rivers and streams.",
        "conservation": "Protected nests and captive breeding.",
        "fun_fact": "It buries itself in sand and ambushes fish with a lightning-fast strike.",
    },
    "Equus africanus": {
        "region": "Horn of Africa",
        "population": "Fewer than 600 (decreasing)",
        "threats": "Hunting, competition with livestock, and drought.",
        "habitat": "Arid and semi-arid scrub.",
        "conservation": "Protected areas and water management.",
        "fun_fact": "It is the wild ancestor of the domestic donkey and needs very little water.",
    },
    "Gazella cuvieri": {
        "region": "North Africa",
        "population": "About 2,000–4,000 (decreasing)",
        "threats": "Hunting and habitat loss.",
        "habitat": "Mountains, scrub, and grassland.",
        "conservation": "Protected areas and hunting bans.",
        "fun_fact": "It is unusually dark for a gazelle, which helps it blend into rocky terrain.",
    },
    "Gazella marica": {
        "region": "Arabian Peninsula",
        "population": "Declining (IUCN)",
        "threats": "Hunting and habitat loss.",
        "habitat": "Sand and gravel deserts.",
        "conservation": "Protected areas and reintroduction.",
        "fun_fact": "Its coat turns pale in summer and darker in winter, and it can go without drinking water.",
    },
    "Centrochelys sulcata": {
        "region": "Sahel, Africa",
        "population": "Declining (IUCN)",
        "threats": "Collection for food and the pet trade and habitat loss.",
        "habitat": "Dry savanna and desert margins.",
        "conservation": "Protected areas and trade controls.",
        "fun_fact": "The third-largest tortoise, it digs long burrows to escape the desert heat.",
    },
    "Gopherus agassizii": {
        "region": "Mojave Desert, southwestern United States",
        "population": "Declining (IUCN)",
        "threats": "Habitat loss, disease, ravens, and off-road vehicles.",
        "habitat": "Mojave Desert scrub.",
        "conservation": "Protected habitat and predator control.",
        "fun_fact": "It spends most of its life underground and can survive a year without drinking.",
    },
    "Chlamydotis macqueenii": {
        "region": "Central Asia and the Middle East",
        "population": "Declining (IUCN)",
        "threats": "Hunting and habitat loss.",
        "habitat": "Arid steppe and desert.",
        "conservation": "Hunting bans and protected areas.",
        "fun_fact": "Males perform a striking courtship strut with the neck thrown back.",
    },
    "Chlamydotis undulata": {
        "region": "North Africa and the Canary Islands",
        "population": "Declining (IUCN)",
        "threats": "Hunting and habitat loss.",
        "habitat": "Desert and semi-desert scrub.",
        "conservation": "Protected areas and hunting bans.",
        "fun_fact": "It is well camouflaged and prefers to run rather than fly when disturbed.",
    },
    "Dipodomys ingens": {
        "region": "California, United States",
        "population": "Declining (IUCN)",
        "threats": "Habitat loss, drought, and agriculture.",
        "habitat": "Arid grassland and scrub.",
        "conservation": "Protected reserves and habitat management.",
        "fun_fact": "It leaps on powerful hind legs and gets water mostly from seeds.",
    },
    "Macrotis lagotis": {
        "region": "Australia",
        "population": "Declining (IUCN)",
        "threats": "Predation by foxes and cats and habitat loss.",
        "habitat": "Arid grasslands and desert.",
        "conservation": "Fencing, predator control, and reintroduction.",
        "fun_fact": "Its long, silky ears and rabbit-like look make it an Australian Easter symbol.",
    },
    "Testudo kleinmanni": {
        "region": "Libya and Egypt",
        "population": "Declining (IUCN)",
        "threats": "Collection for the pet trade and habitat loss.",
        "habitat": "Coastal desert and scrub.",
        "conservation": "Trade controls and protected areas.",
        "fun_fact": "It is one of the smallest tortoises, rarely more than 13 cm long.",
    },
    "Budorcas taxicolor": {
        "region": "Eastern Himalayas",
        "population": "Declining (IUCN)",
        "threats": "Hunting and habitat loss.",
        "habitat": "Mountain forests and alpine meadows.",
        "conservation": "Protected areas and anti-poaching.",
        "fun_fact": "It is a strange goat-antelope that climbs steep slopes and rubs scent from a greasy skin.",
    },
    "Moschus moschiferus": {
        "region": "Siberia and East Asia",
        "population": "Declining (IUCN)",
        "threats": "Poaching for musk and habitat loss.",
        "habitat": "Taiga and mountain forest.",
        "conservation": "Protected areas and trade controls.",
        "fun_fact": "It has no antlers; males use long, tusklike canine teeth in fights.",
    },
    "Vultur gryphus": {
        "region": "Andes of South America",
        "population": "About 6,700 mature individuals (decreasing)",
        "threats": "Poisoning, hunting, and habitat loss.",
        "habitat": "Andean mountains and coasts.",
        "conservation": "Protected areas and anti-poisoning efforts.",
        "fun_fact": "With a 3.3-metre wingspan, it is one of the largest flying birds.",
    },
    "Hippocamelus antisensis": {
        "region": "Andes of Peru and Bolivia",
        "population": "Declining (IUCN)",
        "threats": "Hunting and habitat loss.",
        "habitat": "High-altitude grasslands and rocky slopes.",
        "conservation": "Protected areas and hunting bans.",
        "fun_fact": "Also called the taruca, it has forked antlers unlike other deer in the region.",
    },
    "Capricornis sumatraensis": {
        "region": "Southeast Asia",
        "population": "Declining (IUCN)",
        "threats": "Hunting and habitat loss.",
        "habitat": "Forests and rocky mountains.",
        "conservation": "Protected areas and trade controls.",
        "fun_fact": "It is a shy goat-antelope that stands motionless on cliffs to avoid detection.",
    },
    "Catreus wallichii": {
        "region": "Himalayas",
        "population": "Declining (IUCN)",
        "threats": "Hunting, egg collecting, and habitat loss.",
        "habitat": "Steep grassy slopes and scrub.",
        "conservation": "Protected areas and breeding programmes.",
        "fun_fact": "Pairs duet with a ringing 'cheer' call, and the male has a tall crest.",
    },
    "Ursus thibetanus": {
        "region": "Asia",
        "population": "Declining (IUCN)",
        "threats": "Poaching for bile and paws, and habitat loss.",
        "habitat": "Forests and mountain shrubland.",
        "conservation": "Protected areas and trade controls.",
        "fun_fact": "Its chest crescent is white, and it spends much of the year in trees.",
    },
    "Tragopan blythii": {
        "region": "Eastern Himalayas",
        "population": "Declining (IUCN)",
        "threats": "Hunting and habitat loss.",
        "habitat": "Mountain forest undergrowth.",
        "conservation": "Protected areas and community forest management.",
        "fun_fact": "Males inflate a hidden pair of blue-and-red horns during courtship.",
    },
    "Megadyptes antipodes": {
        "region": "New Zealand",
        "population": "About 1,700 pairs (decreasing)",
        "threats": "Predators, disease, bycatch, and habitat loss.",
        "habitat": "Coastal forest and scrub.",
        "conservation": "Predator control and protected nesting areas.",
        "fun_fact": "It is one of the rarest penguins and has a band of pale feathers on its head.",
    },
    "Nannopterum harrisi": {
        "region": "Galápagos Islands, Ecuador",
        "population": "About 2,000 (fluctuating)",
        "threats": "El Niño events, predators, and hurricanes.",
        "habitat": "Rocky volcanic coastlines.",
        "conservation": "National park protection and monitoring.",
        "fun_fact": "It is the only cormorant that cannot fly, having evolved on a predator-free island.",
    },
    "Larus audouinii": {
        "region": "Mediterranean and west Africa",
        "population": "About 60,000 pairs (fluctuating)",
        "threats": "Fisheries, disturbance, and habitat loss.",
        "habitat": "Mediterranean coasts and islands.",
        "conservation": "Colony protection and fishing regulation.",
        "fun_fact": "It is named for a French naturalist and often feeds at night on fish near the surface.",
    },
    "Pterodroma cahow": {
        "region": "Bermuda",
        "population": "About 500 birds (increasing)",
        "threats": "Predation, storms, and sea-level rise.",
        "habitat": "Isolated offshore islets.",
        "conservation": "Nest boxes, predator control, and translocation.",
        "fun_fact": "Thought extinct for 300 years, it was rediscovered in 1951 and is slowly recovering.",
    },
    "Trichechus manatus": {
        "region": "Caribbean, Gulf of Mexico, and Atlantic coasts",
        "population": "About 13,000 (increasing in places, decreasing elsewhere)",
        "threats": "Boat strikes, entanglement, and habitat loss.",
        "habitat": "Warm coastal waters, rivers, and springs.",
        "conservation": "Protected areas, speed limits, and rescue programmes.",
        "fun_fact": "It grazes underwater like a slow, whiskered elephant sealed in blubber.",
    },
    "Eudyptes chrysocome": {
        "region": "Subantarctic islands",
        "population": "Declining (IUCN)",
        "threats": "Fisheries, climate change, and disease.",
        "habitat": "Rocky subantarctic coasts.",
        "conservation": "Marine protected areas and fishing regulation.",
        "fun_fact": "It hops across rocks with both feet together, hence its name.",
    },
    "Eudyptes chrysolophus": {
        "region": "Subantarctic and Antarctic islands",
        "population": "Declining (IUCN)",
        "threats": "Fisheries, climate change, and introduced predators.",
        "habitat": "Remote subantarctic coasts.",
        "conservation": "Marine protected areas and monitoring.",
        "fun_fact": "Its golden head crest made early explorers name it after 18th-century 'macaronis'.",
    },
    "Diomedea exulans": {
        "region": "Southern Ocean",
        "population": "Declining (IUCN)",
        "threats": "Longline bycatch, plastics, and storms.",
        "habitat": "Open Southern Ocean and remote islands.",
        "conservation": "Bycatch reduction and island protection.",
        "fun_fact": "It has the greatest wingspan of any living bird, up to 3.5 metres.",
    },
    "Phoebastria irrorata": {
        "region": "Galápagos Islands and the Humboldt Current",
        "population": "About 10,000–20,000 pairs (decreasing)",
        "threats": "Longline bycatch, plastic, and fisheries.",
        "habitat": "Ocean and coastal cliffs.",
        "conservation": "Marine protected areas and bycatch reduction.",
        "fun_fact": "It is the only albatross that breeds in the tropics, on Española Island.",
    },
}

# Curated profile facts for the pipeline species. IUCN and Wikipedia do not
# expose these consistently, so classification, diet, lifespan and size are
# written by hand to match the style of the hand-written seed data. Figures
# are approximate and refer to the species as a whole.
FACT_OVERRIDES = {
    "Ailuropoda melanoleuca": {
        "classification": "Mammal · Carnivora · Ursidae",
        "diet": "Herbivore · mostly bamboo",
        "lifespan": "20–30 years",
        "size": "Body 1.2–1.9 m · 70–125 kg",
    },
    "Phascolarctos cinereus": {
        "classification": "Mammal · Diprotodontia · Phascolarctidae",
        "diet": "Herbivore · eucalyptus leaves",
        "lifespan": "10–15 years",
        "size": "Body 60–85 cm · 4–15 kg",
    },
    "Pan paniscus": {
        "classification": "Mammal · Primates · Hominidae",
        "diet": "Omnivore · fruit, leaves, insects",
        "lifespan": "30–40 years",
        "size": "Body 70–100 cm · 30–60 kg",
    },
    "Pan troglodytes": {
        "classification": "Mammal · Primates · Hominidae",
        "diet": "Omnivore · fruit, leaves, meat",
        "lifespan": "40–50 years",
        "size": "Body 90–120 cm · 30–60 kg",
    },
    "Okapia johnstoni": {
        "classification": "Mammal · Artiodactyla · Giraffidae",
        "diet": "Herbivore · leaves, shoots, fruit",
        "lifespan": "20–30 years",
        "size": "Body 1.9–2.5 m · 200–350 kg",
    },
    "Elephas maximus": {
        "classification": "Mammal · Proboscidea · Elephantidae",
        "diet": "Herbivore · grasses, bark, fruit",
        "lifespan": "60–70 years",
        "size": "Body 5.5–6.5 m · 2,700–4,500 kg",
    },
    "Cuon alpinus": {
        "classification": "Mammal · Carnivora · Canidae",
        "diet": "Carnivore · deer, rodents",
        "lifespan": "10–16 years",
        "size": "Body 90–100 cm · 12–20 kg",
    },
    "Lynx pardinus": {
        "classification": "Mammal · Carnivora · Felidae",
        "diet": "Carnivore · mainly rabbits",
        "lifespan": "12–14 years",
        "size": "Body 85–110 cm · 10–13 kg",
    },
    "Panthera leo": {
        "classification": "Mammal · Carnivora · Felidae",
        "diet": "Carnivore · antelope, zebra",
        "lifespan": "12–16 years",
        "size": "Body 1.4–2.5 m · 120–200 kg",
    },
    "Acinonyx jubatus": {
        "classification": "Mammal · Carnivora · Felidae",
        "diet": "Carnivore · gazelles, antelope",
        "lifespan": "10–12 years",
        "size": "Body 1.1–1.5 m · 35–65 kg",
    },
    "Giraffa camelopardalis": {
        "classification": "Mammal · Artiodactyla · Giraffidae",
        "diet": "Herbivore · leaves, acacia",
        "lifespan": "20–25 years",
        "size": "Up to 5.5 m tall · 800–1,200 kg",
    },
    "Panthera uncia": {
        "classification": "Mammal · Carnivora · Felidae",
        "diet": "Carnivore · ibex, marmots",
        "lifespan": "15–18 years",
        "size": "Body 90–120 cm · 22–55 kg",
    },
    "Loxodonta africana": {
        "classification": "Mammal · Proboscidea · Elephantidae",
        "diet": "Herbivore · grasses, bark, fruit",
        "lifespan": "60–70 years",
        "size": "Body 6–7 m · 4,000–6,300 kg",
    },
    "Felis nigripes": {
        "classification": "Mammal · Carnivora · Felidae",
        "diet": "Carnivore · rodents, birds",
        "lifespan": "10–13 years",
        "size": "Body 35–52 cm · 1–2.5 kg",
    },
    "Setonix brachyurus": {
        "classification": "Mammal · Diprotodontia · Macropodidae",
        "diet": "Herbivore · grasses, leaves",
        "lifespan": "About 10 years",
        "size": "Body 40–54 cm · 2.5–5 kg",
    },
    "Carcharodon carcharias": {
        "classification": "Cartilaginous fish · Lamniformes · Lamnidae",
        "diet": "Carnivore · fish, seals",
        "lifespan": "30–70 years",
        "size": "Up to 6 m · up to 2,000 kg",
    },
    "Physeter macrocephalus": {
        "classification": "Mammal · Cetartiodactyla · Physeteridae",
        "diet": "Carnivore · squid, fish",
        "lifespan": "50–70 years",
        "size": "Up to 16 m · up to 40,000 kg",
    },
    "Dugong dugon": {
        "classification": "Mammal · Sirenia · Dugongidae",
        "diet": "Herbivore · seagrass",
        "lifespan": "70+ years",
        "size": "Up to 3 m · 230–420 kg",
    },
    "Enhydra lutris": {
        "classification": "Mammal · Carnivora · Mustelidae",
        "diet": "Carnivore · sea urchins, shellfish",
        "lifespan": "15–20 years",
        "size": "Body 1.0–1.5 m · 14–45 kg",
    },
    "Dermochelys coriacea": {
        "classification": "Reptile · Testudines · Dermochelyidae",
        "diet": "Carnivore · jellyfish",
        "lifespan": "30–50+ years",
        "size": "Shell up to 2.2 m · 250–700 kg",
    },
    "Odobenus rosmarus": {
        "classification": "Mammal · Carnivora · Odobenidae",
        "diet": "Carnivore · clams, seabed invertebrates",
        "lifespan": "20–30 years",
        "size": "Body 2.4–3.5 m · 400–1,700 kg",
    },
    "Hippopotamus amphibius": {
        "classification": "Mammal · Artiodactyla · Hippopotamidae",
        "diet": "Herbivore · grasses",
        "lifespan": "40–50 years",
        "size": "Body 3.5–5.0 m · 1,300–3,200 kg",
    },
    "Gavialis gangeticus": {
        "classification": "Reptile · Crocodilia · Gavialidae",
        "diet": "Carnivore · fish",
        "lifespan": "40–60 years",
        "size": "Body 4–6 m · 160–250 kg",
    },
    "Balaeniceps rex": {
        "classification": "Bird · Pelecaniformes · Balaenicipitidae",
        "diet": "Carnivore · fish, amphibians",
        "lifespan": "35+ years",
        "size": "Up to 1.4 m tall · 4–7 kg",
    },
    "Platanista gangetica": {
        "classification": "Mammal · Cetartiodactyla · Platanistidae",
        "diet": "Carnivore · fish, invertebrates",
        "lifespan": "20–30 years",
        "size": "Body 2.0–2.6 m · 70–90 kg",
    },
    "Choeropsis liberiensis": {
        "classification": "Mammal · Artiodactyla · Hippopotamidae",
        "diet": "Herbivore · leaves, shoots, fruit",
        "lifespan": "30–40 years",
        "size": "Body 1.5–1.8 m · 180–275 kg",
    },
    "Camelus ferus": {
        "classification": "Mammal · Artiodactyla · Camelidae",
        "diet": "Herbivore · desert plants",
        "lifespan": "40–50 years",
        "size": "Body 2.2–3.5 m · 450–690 kg",
    },
    "Nanger dama": {
        "classification": "Mammal · Artiodactyla · Bovidae",
        "diet": "Herbivore · grasses, shrubs",
        "lifespan": "12–15 years",
        "size": "Body 1.4–1.7 m · 35–75 kg",
    },
    "Gazella leptoceros": {
        "classification": "Mammal · Artiodactyla · Bovidae",
        "diet": "Herbivore · desert grasses",
        "lifespan": "About 14 years",
        "size": "Body 1.0–1.2 m · 20–30 kg",
    },
    "Gazella dorcas": {
        "classification": "Mammal · Artiodactyla · Bovidae",
        "diet": "Herbivore · grasses, shrubs",
        "lifespan": "12–15 years",
        "size": "Body 90–110 cm · 15–20 kg",
    },
    "Pongo pygmaeus": {
        "classification": "Mammal · Primates · Hominidae",
        "diet": "Omnivore · fruit, leaves, insects",
        "lifespan": "35–45 years",
        "size": "Body 1.1–1.5 m · 30–90 kg",
    },
    "Gorilla gorilla": {
        "classification": "Mammal · Primates · Hominidae",
        "diet": "Herbivore · leaves, shoots, fruit",
        "lifespan": "35–40 years",
        "size": "Body 1.3–1.8 m · 70–180 kg",
    },
    "Manis javanica": {
        "classification": "Mammal · Pholidota · Manidae",
        "diet": "Carnivore · ants, termites",
        "lifespan": "8–12 years",
        "size": "Body 40–65 cm · 3–10 kg",
    },
    "Indri indri": {
        "classification": "Mammal · Primates · Indriidae",
        "diet": "Herbivore · leaves, fruit",
        "lifespan": "15–20 years",
        "size": "Body 64–72 cm · 6–9.5 kg",
    },
    "Balaenoptera physalus": {
        "classification": "Mammal · Cetartiodactyla · Balaenopteridae",
        "diet": "Carnivore · krill, small fish",
        "lifespan": "80–90 years",
        "size": "Up to 24 m · up to 70,000 kg",
    },
    "Eubalaena glacialis": {
        "classification": "Mammal · Cetartiodactyla · Balaenidae",
        "diet": "Carnivore · copepods, krill",
        "lifespan": "50–70 years",
        "size": "Up to 16 m · up to 70,000 kg",
    },
    "Mobula birostris": {
        "classification": "Cartilaginous fish · Myliobatiformes · Mobulidae",
        "diet": "Filter feeder · plankton",
        "lifespan": "20–50 years",
        "size": "Wingspan up to 7 m · up to 2,000 kg",
    },
    "Neomonachus schauinslandi": {
        "classification": "Mammal · Carnivora · Phocidae",
        "diet": "Carnivore · fish, squid, crustaceans",
        "lifespan": "25–30 years",
        "size": "Body 2.1–2.4 m · 170–300 kg",
    },
    "Mustela nigripes": {
        "classification": "Mammal · Carnivora · Mustelidae",
        "diet": "Carnivore · prairie dogs",
        "lifespan": "6–9 years",
        "size": "Body 38–50 cm · 0.6–1.4 kg",
    },
    "Equus grevyi": {
        "classification": "Mammal · Perissodactyla · Equidae",
        "diet": "Herbivore · grasses",
        "lifespan": "20–25 years",
        "size": "Body 2.5–3.0 m · 350–450 kg",
    },
    "Bison bison": {
        "classification": "Mammal · Artiodactyla · Bovidae",
        "diet": "Herbivore · grasses, sedges",
        "lifespan": "15–20 years",
        "size": "Body 2.0–3.8 m · 400–1,000 kg",
    },
    "Canis simensis": {
        "classification": "Mammal · Carnivora · Canidae",
        "diet": "Carnivore · rodents",
        "lifespan": "8–10 years",
        "size": "Body 80–100 cm · 11–20 kg",
    },
    "Inia geoffrensis": {
        "classification": "Mammal · Cetartiodactyla · Iniidae",
        "diet": "Carnivore · fish, crustaceans",
        "lifespan": "30+ years",
        "size": "Body 1.5–2.5 m · 85–185 kg",
    },
    "Pteronura brasiliensis": {
        "classification": "Mammal · Carnivora · Mustelidae",
        "diet": "Carnivore · fish",
        "lifespan": "10–13 years",
        "size": "Up to 1.8 m · 22–32 kg",
    },
    "Macrochelys temminckii": {
        "classification": "Reptile · Testudines · Chelydridae",
        "diet": "Carnivore · fish, molluscs, amphibians",
        "lifespan": "20–70 years",
        "size": "Shell up to 80 cm · 8–80 kg",
    },
    "Crocodylus niloticus": {
        "classification": "Reptile · Crocodilia · Crocodylidae",
        "diet": "Carnivore · fish, mammals",
        "lifespan": "45–70 years",
        "size": "Body 4–5 m · 225–750 kg",
    },
    "Felis margarita": {
        "classification": "Mammal · Carnivora · Felidae",
        "diet": "Carnivore · rodents, birds, reptiles",
        "lifespan": "13+ years",
        "size": "Body 40–57 cm · 1.4–3.4 kg",
    },
    "Capra nubiana": {
        "classification": "Mammal · Artiodactyla · Bovidae",
        "diet": "Herbivore · grasses, shrubs",
        "lifespan": "15–17 years",
        "size": "Body 1.0–1.5 m · 25–80 kg",
    },
    "Equus hemionus": {
        "classification": "Mammal · Perissodactyla · Equidae",
        "diet": "Herbivore · grasses, shrubs",
        "lifespan": "20–30 years",
        "size": "Body 2.0–2.5 m · 200–260 kg",
    },
    "Capra walie": {
        "classification": "Mammal · Artiodactyla · Bovidae",
        "diet": "Herbivore · grasses, shrubs",
        "lifespan": "15–20 years",
        "size": "Body 1.2–1.4 m · 80–120 kg",
    },
    "Capra caucasica": {
        "classification": "Mammal · Artiodactyla · Bovidae",
        "diet": "Herbivore · grasses, leaves",
        "lifespan": "12–15 years",
        "size": "Body 1.0–1.4 m · 65–100 kg",
    },
    "Nilgiritragus hylocrius": {
        "classification": "Mammal · Artiodactyla · Bovidae",
        "diet": "Herbivore · grasses, herbs",
        "lifespan": "15–20 years",
        "size": "Body 1.0–1.4 m · 50–100 kg",
    },
    "Macaca sylvanus": {
        "classification": "Mammal · Primates · Cercopithecidae",
        "diet": "Omnivore · fruit, leaves, insects",
        "lifespan": "20–25 years",
        "size": "Body 45–70 cm · 5–16 kg",
    },
    "Tremarctos ornatus": {
        "classification": "Mammal · Carnivora · Ursidae",
        "diet": "Omnivore · fruit, bromeliads, small animals",
        "lifespan": "20–25 years",
        "size": "Body 1.2–2.0 m · 60–175 kg",
    },
    "Leopardus jacobita": {
        "classification": "Mammal · Carnivora · Felidae",
        "diet": "Carnivore · rodents, birds",
        "lifespan": "10–15 years",
        "size": "Body 57–65 cm · 4–7 kg",
    },
    "Ammotragus lervia": {
        "classification": "Mammal · Artiodactyla · Bovidae",
        "diet": "Herbivore · grasses, shrubs",
        "lifespan": "15–20 years",
        "size": "Body 1.3–1.7 m · 40–140 kg",
    },
    "Ovis vignei": {
        "classification": "Mammal · Artiodactyla · Bovidae",
        "diet": "Herbivore · grasses, herbs",
        "lifespan": "10–15 years",
        "size": "Body 1.1–1.5 m · 35–90 kg",
    },
    "Gyps coprotheres": {
        "classification": "Bird · Accipitriformes · Accipitridae",
        "diet": "Carnivore · carrion",
        "lifespan": "30–40 years",
        "size": "Length 96–115 cm · 7–11 kg",
    },
    "Neophron percnopterus": {
        "classification": "Bird · Accipitriformes · Accipitridae",
        "diet": "Carnivore · carrion, eggs",
        "lifespan": "20–30 years",
        "size": "Length 54–70 cm · 1.6–2.4 kg",
    },
    "Amblyrhynchus cristatus": {
        "classification": "Reptile · Squamata · Iguanidae",
        "diet": "Herbivore · marine algae",
        "lifespan": "30–40 years",
        "size": "Body 0.6–1.3 m · up to 12 kg",
    },
    "Spheniscus mendiculus": {
        "classification": "Bird · Sphenisciformes · Spheniscidae",
        "diet": "Carnivore · fish",
        "lifespan": "15–20 years",
        "size": "Height 48–53 cm · 1.7–2.5 kg",
    },
    "Spheniscus demersus": {
        "classification": "Bird · Sphenisciformes · Spheniscidae",
        "diet": "Carnivore · fish, squid",
        "lifespan": "10–15 years",
        "size": "Height 60–70 cm · 2–3.5 kg",
    },
    "Spheniscus humboldti": {
        "classification": "Bird · Sphenisciformes · Spheniscidae",
        "diet": "Carnivore · fish",
        "lifespan": "15–20 years",
        "size": "Height 56–70 cm · 3.6–5.9 kg",
    },
    "Monachus monachus": {
        "classification": "Mammal · Carnivora · Phocidae",
        "diet": "Carnivore · fish, octopus",
        "lifespan": "20–25 years",
        "size": "Body 2.3–2.8 m · 240–300 kg",
    },
    "Lontra felina": {
        "classification": "Mammal · Carnivora · Mustelidae",
        "diet": "Carnivore · fish, crustaceans",
        "lifespan": "15–20 years",
        "size": "Body 0.6–0.8 m · 3–5 kg",
    },
    "Neophoca cinerea": {
        "classification": "Mammal · Carnivora · Otariidae",
        "diet": "Carnivore · fish, squid",
        "lifespan": "20–25 years",
        "size": "Body 1.8–2.5 m · 100–300 kg",
    },
    "Arctocephalus galapagoensis": {
        "classification": "Mammal · Carnivora · Otariidae",
        "diet": "Carnivore · fish, squid",
        "lifespan": "20–25 years",
        "size": "Body 1.3–1.8 m · 30–65 kg",
    },
    "Geospiza heliobates": {
        "classification": "Bird · Passeriformes · Thraupidae",
        "diet": "Omnivore · insects, nectar",
        "lifespan": "5–10 years",
        "size": "Length 12–13 cm · about 18 g",
    },
    "Cyclura lewisi": {
        "classification": "Reptile · Squamata · Iguanidae",
        "diet": "Herbivore · leaves, fruit, flowers",
        "lifespan": "50–60+ years",
        "size": "Body 1.2–1.5 m · 10–14 kg",
    },
    "Oryx dammah": {
        "classification": "Mammal · Artiodactyla · Bovidae",
        "diet": "Herbivore · grasses, herbs, fruit",
        "lifespan": "15–20 years",
        "size": "Body 1.5–2.1 m · 100–210 kg",
    },
    "Zalophus wollebaeki": {
        "classification": "Mammal · Carnivora · Otariidae",
        "diet": "Carnivore · fish, squid",
        "lifespan": "15–20 years",
        "size": "Body 1.5–2.3 m · 50–400 kg",
    },
    "Cephalorhynchus hectori": {
        "classification": "Mammal · Cetartiodactyla · Delphinidae",
        "diet": "Carnivore · fish, squid",
        "lifespan": "About 20 years",
        "size": "Body 1.2–1.5 m · 40–60 kg",
    },
    "Orcaella brevirostris": {
        "classification": "Mammal · Cetartiodactyla · Delphinidae",
        "diet": "Carnivore · fish, crustaceans",
        "lifespan": "About 30 years",
        "size": "Body 2.0–2.75 m · 90–200 kg",
    },
    "Pristis pristis": {
        "classification": "Fish · Rhinopristiformes · Pristidae",
        "diet": "Carnivore · fish, crustaceans",
        "lifespan": "About 30 years",
        "size": "Body up to 6.5 m · up to 600 kg",
    },
    "Equus zebra": {
        "classification": "Mammal · Perissodactyla · Equidae",
        "diet": "Herbivore · grasses",
        "lifespan": "25–30 years",
        "size": "Body 2.1–2.6 m · 240–370 kg",
    },
    "Tragelaphus buxtoni": {
        "classification": "Mammal · Artiodactyla · Bovidae",
        "diet": "Herbivore · shrubs, herbs, grasses",
        "lifespan": "About 15 years",
        "size": "Body 1.9–2.6 m · 150–300 kg",
    },
    "Bos mutus": {
        "classification": "Mammal · Artiodactyla · Bovidae",
        "diet": "Herbivore · grasses, sedges",
        "lifespan": "About 20 years",
        "size": "Body 2.0–2.6 m · 300–1,000 kg",
    },
    "Cetorhinus maximus": {
        "classification": "Fish · Lamniformes · Cetorhinidae",
        "diet": "Filter feeder · plankton",
        "lifespan": "About 30 years",
        "size": "Body 6–10 m · up to 4,000 kg",
    },
    "Rhinoplax vigil": {
        "classification": "Bird · Bucerotiformes · Bucerotidae",
        "diet": "Omnivore · fruit, figs, insects",
        "lifespan": "25–30 years",
        "size": "Length about 1.1–1.2 m · 2.5–3 kg",
    },
    "Pongo tapanuliensis": {
        "classification": "Mammal · Primates · Hominidae",
        "diet": "Omnivore · fruit, leaves, insects",
        "lifespan": "30–40 years",
        "size": "Body 1.1–1.4 m · 40–90 kg",
    },
    "Nomascus leucogenys": {
        "classification": "Mammal · Primates · Hylobatidae",
        "diet": "Omnivore · fruit, leaves, insects",
        "lifespan": "28–30 years",
        "size": "Body 45–60 cm · 5–8 kg",
    },
    "Tapirus indicus": {
        "classification": "Mammal · Perissodactyla · Tapiridae",
        "diet": "Herbivore · leaves, shoots, fruit",
        "lifespan": "25–30 years",
        "size": "Body 1.8–2.5 m · 250–320 kg",
    },
    "Dicerorhinus sumatrensis": {
        "classification": "Mammal · Perissodactyla · Rhinocerotidae",
        "diet": "Herbivore · leaves, twigs, fruit",
        "lifespan": "30–45 years",
        "size": "Body 2.4–3.2 m · 500–950 kg",
    },
    "Hylobates moloch": {
        "classification": "Mammal · Primates · Hylobatidae",
        "diet": "Omnivore · fruit, leaves, flowers",
        "lifespan": "About 25 years",
        "size": "Body 45–65 cm · 5–9 kg",
    },
    "Ateles hybridus": {
        "classification": "Mammal · Primates · Atelidae",
        "diet": "Frugivore · fruit, seeds, leaves",
        "lifespan": "20–25 years",
        "size": "Body 45–55 cm · 6–9 kg",
    },
    "Manis pentadactyla": {
        "classification": "Mammal · Pholidota · Manidae",
        "diet": "Insectivore · ants, termites",
        "lifespan": "10–15 years",
        "size": "Body 40–58 cm · 2–7 kg",
    },
    "Brachyteles arachnoides": {
        "classification": "Mammal · Primates · Atelidae",
        "diet": "Herbivore · leaves, fruit, seeds",
        "lifespan": "25–28 years",
        "size": "Body 45–65 cm · 9–15 kg",
    },
    "Leontopithecus rosalia": {
        "classification": "Mammal · Primates · Callitrichidae",
        "diet": "Omnivore · insects, fruit, small animals",
        "lifespan": "About 15 years",
        "size": "Body 20–34 cm · 500–700 g",
    },
    "Rhinopithecus roxellana": {
        "classification": "Mammal · Primates · Cercopithecidae",
        "diet": "Herbivore · lichen, leaves, buds",
        "lifespan": "20–25 years",
        "size": "Body 55–75 cm · 12–40 kg",
    },
    "Lamna nasus": {
        "classification": "Cartilaginous fish · Lamniformes · Lamnidae",
        "diet": "Carnivore · fish, squid",
        "lifespan": "30–40 years",
        "size": "Up to 3.5 m · up to 230 kg",
    },
    "Sphyrna mokarran": {
        "classification": "Cartilaginous fish · Carcharhiniformes · Sphyrnidae",
        "diet": "Carnivore · rays, fish, cephalopods",
        "lifespan": "30–40 years",
        "size": "Up to 6 m · up to 580 kg",
    },
    "Isurus oxyrinchus": {
        "classification": "Cartilaginous fish · Lamniformes · Lamnidae",
        "diet": "Carnivore · fish, squid",
        "lifespan": "25–30 years",
        "size": "Up to 4 m · up to 570 kg",
    },
    "Carcharhinus longimanus": {
        "classification": "Cartilaginous fish · Carcharhiniformes · Carcharhinidae",
        "diet": "Carnivore · fish, squid, seabirds",
        "lifespan": "About 25 years",
        "size": "Up to 3 m · up to 170 kg",
    },
    "Mobula mobular": {
        "classification": "Cartilaginous fish · Myliobatiformes · Mobulidae",
        "diet": "Filter feeder · plankton",
        "lifespan": "15–20 years",
        "size": "Up to 3.5 m wide · up to 300 kg",
    },
    "Eubalaena japonica": {
        "classification": "Mammal · Cetartiodactyla · Balaenidae",
        "diet": "Carnivore · krill, copepods",
        "lifespan": "50–70 years",
        "size": "13–16 m · up to 80,000 kg",
    },
    "Thunnus obesus": {
        "classification": "Bony fish · Scombriformes · Scombridae",
        "diet": "Carnivore · fish, squid",
        "lifespan": "10–15 years",
        "size": "Up to 2.5 m · up to 200 kg",
    },
    "Sphyrna lewini": {
        "classification": "Cartilaginous fish · Carcharhiniformes · Sphyrnidae",
        "diet": "Carnivore · fish, squid, crustaceans",
        "lifespan": "About 30 years",
        "size": "Up to 3.5 m · up to 150 kg",
    },
    "Somniosus microcephalus": {
        "classification": "Cartilaginous fish · Squaliformes · Somniosidae",
        "diet": "Carnivore · fish, seals, squid",
        "lifespan": "200–400 years",
        "size": "Up to 6 m · up to 1,000 kg",
    },
    "Rhinoceros unicornis": {
        "classification": "Mammal · Perissodactyla · Rhinocerotidae",
        "diet": "Herbivore · grasses, leaves, fruit",
        "lifespan": "40–45 years",
        "size": "Body 3.1–3.8 m · 1,600–2,700 kg",
    },
    "Beatragus hunteri": {
        "classification": "Mammal · Artiodactyla · Bovidae",
        "diet": "Herbivore · grasses",
        "lifespan": "About 15 years",
        "size": "Body 1.2–2.0 m · 80–118 kg",
    },
    "Ardeotis nigriceps": {
        "classification": "Bird · Otidiformes · Otididae",
        "diet": "Omnivore · insects, seeds, reptiles",
        "lifespan": "About 15 years",
        "size": "Up to 1.2 m · up to 15 kg",
    },
    "Otis tarda": {
        "classification": "Bird · Otidiformes · Otididae",
        "diet": "Omnivore · plants, insects, small animals",
        "lifespan": "10–15 years",
        "size": "Up to 1.1 m · up to 16 kg",
    },
    "Kobus megaceros": {
        "classification": "Mammal · Artiodactyla · Bovidae",
        "diet": "Herbivore · aquatic grasses",
        "lifespan": "About 10 years",
        "size": "Body 1.6–1.8 m · 70–120 kg",
    },
    "Nanger soemmerringii": {
        "classification": "Mammal · Artiodactyla · Bovidae",
        "diet": "Herbivore · grasses, browse",
        "lifespan": "10–14 years",
        "size": "Body 1.3–1.5 m · 38–46 kg",
    },
    "Gazella subgutturosa": {
        "classification": "Mammal · Artiodactyla · Bovidae",
        "diet": "Herbivore · grasses, herbs",
        "lifespan": "10–12 years",
        "size": "Body 0.9–1.2 m · 18–40 kg",
    },
    "Bos gaurus": {
        "classification": "Mammal · Artiodactyla · Bovidae",
        "diet": "Herbivore · grasses, leaves, bamboo",
        "lifespan": "20–25 years",
        "size": "Body 2.4–3.3 m · 650–1,000 kg",
    },
    "Rucervus eldii": {
        "classification": "Mammal · Artiodactyla · Cervidae",
        "diet": "Herbivore · grasses, aquatic plants",
        "lifespan": "18–20 years",
        "size": "Body 1.5–1.8 m · 60–150 kg",
    },
    "Pangasianodon gigas": {
        "classification": "Bony fish · Siluriformes · Pangasiidae",
        "diet": "Herbivore · plants, algae",
        "lifespan": "About 30 years",
        "size": "Up to 3 m · up to 300 kg",
    },
    "Neophocaena asiaeorientalis": {
        "classification": "Mammal · Cetartiodactyla · Phocoenidae",
        "diet": "Carnivore · fish, shrimp",
        "lifespan": "20–25 years",
        "size": "1.2–1.9 m · 30–70 kg",
    },
    "Crocodylus intermedius": {
        "classification": "Reptile · Crocodilia · Crocodylidae",
        "diet": "Carnivore · fish, reptiles, mammals",
        "lifespan": "50–70 years",
        "size": "Up to 5 m · up to 400 kg",
    },
    "Alligator sinensis": {
        "classification": "Reptile · Crocodilia · Alligatoridae",
        "diet": "Carnivore · snails, fish, small mammals",
        "lifespan": "50+ years",
        "size": "1.5–2.1 m · 40–50 kg",
    },
    "Huso huso": {
        "classification": "Bony fish · Acipenseriformes · Acipenseridae",
        "diet": "Carnivore · fish, molluscs",
        "lifespan": "100+ years",
        "size": "Up to 8 m · up to 1,500 kg",
    },
    "Chitra chitra": {
        "classification": "Reptile · Testudines · Trionychidae",
        "diet": "Carnivore · fish, crustaceans",
        "lifespan": "60+ years",
        "size": "Shell up to 1.4 m · up to 150 kg",
    },
    "Acipenser gueldenstaedtii": {
        "classification": "Bony fish · Acipenseriformes · Acipenseridae",
        "diet": "Carnivore · molluscs, crustaceans, fish",
        "lifespan": "40–50 years",
        "size": "Up to 2.3 m · up to 115 kg",
    },
    "Acipenser baerii": {
        "classification": "Bony fish · Acipenseriformes · Acipenseridae",
        "diet": "Carnivore · benthic invertebrates",
        "lifespan": "40–60 years",
        "size": "Up to 2 m · up to 65 kg",
    },
    "Scleropages formosus": {
        "classification": "Bony fish · Osteoglossiformes · Osteoglossidae",
        "diet": "Carnivore · fish, insects, frogs",
        "lifespan": "10–15 years",
        "size": "Up to 90 cm · up to 7 kg",
    },
    "Equus africanus": {
        "classification": "Mammal · Perissodactyla · Equidae",
        "diet": "Herbivore · grasses, shrubs",
        "lifespan": "25–30 years",
        "size": "Body 2.0–2.4 m · 200–280 kg",
    },
    "Gazella cuvieri": {
        "classification": "Mammal · Artiodactyla · Bovidae",
        "diet": "Herbivore · grasses, leaves",
        "lifespan": "12–15 years",
        "size": "Body 0.9–1.1 m · 20–35 kg",
    },
    "Gazella marica": {
        "classification": "Mammal · Artiodactyla · Bovidae",
        "diet": "Herbivore · grasses, shrubs",
        "lifespan": "10–14 years",
        "size": "Body 0.9–1.1 m · 15–25 kg",
    },
    "Centrochelys sulcata": {
        "classification": "Reptile · Testudines · Testudinidae",
        "diet": "Herbivore · grasses, plants",
        "lifespan": "50–80 years",
        "size": "Shell up to 83 cm · up to 100 kg",
    },
    "Gopherus agassizii": {
        "classification": "Reptile · Testudines · Testudinidae",
        "diet": "Herbivore · grasses, wildflowers",
        "lifespan": "50–80 years",
        "size": "Shell up to 38 cm · 4–7 kg",
    },
    "Chlamydotis macqueenii": {
        "classification": "Bird · Otidiformes · Otididae",
        "diet": "Omnivore · insects, seeds, plants",
        "lifespan": "12–15 years",
        "size": "Up to 75 cm · 1.5–3 kg",
    },
    "Chlamydotis undulata": {
        "classification": "Bird · Otidiformes · Otididae",
        "diet": "Omnivore · insects, seeds, plants",
        "lifespan": "12–15 years",
        "size": "Up to 70 cm · 1.4–3.2 kg",
    },
    "Dipodomys ingens": {
        "classification": "Mammal · Rodentia · Heteromyidae",
        "diet": "Granivore · seeds, plants",
        "lifespan": "5–8 years",
        "size": "Body 15–20 cm · 100–150 g",
    },
    "Macrotis lagotis": {
        "classification": "Mammal · Peramelemorphia · Thylacomyidae",
        "diet": "Omnivore · seeds, insects, bulbs",
        "lifespan": "5–7 years",
        "size": "Body 55–80 cm · 800–2,500 g",
    },
    "Testudo kleinmanni": {
        "classification": "Reptile · Testudines · Testudinidae",
        "diet": "Herbivore · grasses, plants",
        "lifespan": "30–50 years",
        "size": "Shell up to 13 cm · up to 400 g",
    },
    "Budorcas taxicolor": {
        "classification": "Mammal · Artiodactyla · Bovidae",
        "diet": "Herbivore · grasses, leaves, bamboo",
        "lifespan": "15–18 years",
        "size": "Body 1.7–2.2 m · 250–400 kg",
    },
    "Moschus moschiferus": {
        "classification": "Mammal · Artiodactyla · Moschidae",
        "diet": "Herbivore · lichen, leaves, herbs",
        "lifespan": "10–14 years",
        "size": "Body 0.9–1.0 m · 7–17 kg",
    },
    "Vultur gryphus": {
        "classification": "Bird · Cathartiformes · Cathartidae",
        "diet": "Carnivore · carrion",
        "lifespan": "50–70 years",
        "size": "Wingspan up to 3.3 m · up to 15 kg",
    },
    "Hippocamelus antisensis": {
        "classification": "Mammal · Artiodactyla · Cervidae",
        "diet": "Herbivore · grasses, herbs",
        "lifespan": "10–12 years",
        "size": "Body 1.3–1.6 m · 45–65 kg",
    },
    "Capricornis sumatraensis": {
        "classification": "Mammal · Artiodactyla · Bovidae",
        "diet": "Herbivore · leaves, grasses, shoots",
        "lifespan": "10–15 years",
        "size": "Body 1.4–1.8 m · 85–140 kg",
    },
    "Moschus fuscus": {
        "classification": "Mammal · Artiodactyla · Moschidae",
        "diet": "Herbivore · grasses, moss, leaves",
        "lifespan": "10–14 years",
        "size": "Body 0.7–1.0 m · 10–15 kg",
    },
    "Catreus wallichii": {
        "classification": "Bird · Galliformes · Phasianidae",
        "diet": "Omnivore · seeds, roots, insects",
        "lifespan": "About 15 years",
        "size": "Up to 70 cm · 1–1.5 kg",
    },
    "Ursus thibetanus": {
        "classification": "Mammal · Carnivora · Ursidae",
        "diet": "Omnivore · fruit, insects, small animals",
        "lifespan": "25–30 years",
        "size": "Body 1.2–1.9 m · 60–200 kg",
    },
    "Tragopan blythii": {
        "classification": "Bird · Galliformes · Phasianidae",
        "diet": "Omnivore · seeds, berries, insects",
        "lifespan": "About 12 years",
        "size": "Up to 70 cm · 1–2.5 kg",
    },
    "Megadyptes antipodes": {
        "classification": "Bird · Sphenisciformes · Spheniscidae",
        "diet": "Carnivore · fish, squid",
        "lifespan": "20+ years",
        "size": "Body 66–79 cm · 5–8 kg",
    },
    "Nannopterum harrisi": {
        "classification": "Bird · Suliformes · Phalacrocoracidae",
        "diet": "Carnivore · fish, octopus",
        "lifespan": "15–20 years",
        "size": "Body 89–100 cm · 2.5–5 kg",
    },
    "Larus audouinii": {
        "classification": "Bird · Charadriiformes · Laridae",
        "diet": "Carnivore · fish, squid, discards",
        "lifespan": "15–20 years",
        "size": "Body 44–52 cm · 500–700 g",
    },
    "Pterodroma cahow": {
        "classification": "Bird · Procellariiformes · Procellariidae",
        "diet": "Carnivore · fish, squid",
        "lifespan": "20–30 years",
        "size": "Body 38 cm · 250–350 g",
    },
    "Trichechus manatus": {
        "classification": "Mammal · Sirenia · Trichechidae",
        "diet": "Herbivore · seagrass, aquatic plants",
        "lifespan": "About 60 years",
        "size": "Up to 4 m · up to 600 kg",
    },
    "Eudyptes chrysocome": {
        "classification": "Bird · Sphenisciformes · Spheniscidae",
        "diet": "Carnivore · krill, fish, squid",
        "lifespan": "15–20 years",
        "size": "Body 45–58 cm · 2–3.5 kg",
    },
    "Eudyptes chrysolophus": {
        "classification": "Bird · Sphenisciformes · Spheniscidae",
        "diet": "Carnivore · krill, fish, squid",
        "lifespan": "10–15 years",
        "size": "Body 51–63 cm · 3–6 kg",
    },
    "Diomedea exulans": {
        "classification": "Bird · Procellariiformes · Diomedeidae",
        "diet": "Carnivore · fish, squid",
        "lifespan": "40–60 years",
        "size": "Wingspan up to 3.5 m · 6–12 kg",
    },
    "Phoebastria irrorata": {
        "classification": "Bird · Procellariiformes · Diomedeidae",
        "diet": "Carnivore · fish, squid",
        "lifespan": "20–25 years",
        "size": "Wingspan up to 2.5 m · 3–4 kg",
    },
    "Puffinus mauretanicus": {
        "classification": "Bird · Procellariiformes · Procellariidae",
        "diet": "Carnivore · fish, squid",
        "lifespan": "10–15 years",
        "size": "Body 34–40 cm · 400–500 g",
    }
}

FIRST_SPECIES_ID = 20

MAX_LOCATIONS = 4


def join_names(entries):
    """Join IUCN list values, dropping blanks and duplicates."""

    seen = set()
    names = []

    for entry in entries or []:

        name = entry.get("description", {}).get("en")

        if not name or name in seen:
            continue

        seen.add(name)
        names.append(name)

    return "; ".join(names) or None


def native_locations(detail):
    """IUCN location entries that belong to the species' native range.

    An assessment also lists introduced, reintroduced and vagrant
    records. Only native and reintroduced range should shape the
    distribution map and region summary, so the rest are dropped.
    """

    result = []

    for location in detail.get("locations") or []:

        origin = (location.get("origin") or "").lower()
        presence = (location.get("presence") or "").lower()

        if origin not in ("native", "reintroduced"):
            continue

        if presence == "extinct":
            continue

        result.append(location)

    return result


def fetch_iucn(scientific_name):
    payload = get_taxon(scientific_name)

    taxon = payload["taxon"]

    assessment = pick_assessment(payload.get("assessments") or [])

    time.sleep(IUCN_DELAY)

    detail = get_assessment(assessment["assessment_id"])

    category = detail.get("red_list_category") or {}

    locations = native_locations(detail)

    location_codes = [
        (location.get("code"), location.get("description", {}).get("en"))
        for location in locations
    ]

    return {
        "name": NAME_OVERRIDES.get(
            scientific_name,
            english_common_name(taxon, taxon.get("scientific_name"))
        ),
        "scientific_name": taxon.get("scientific_name"),
        "status": category.get("code"),
        "habitat": join_names(detail.get("habitats")),
        "threats": join_names(detail.get("threats")),
        "conservation": join_names(detail.get("conservation_actions")),
        "region": join_names(locations),
        "population_trend": (
            detail.get("population_trend") or {}
        ).get("description", {}).get("en"),
        "location_codes": location_codes,
        "sources": {
            "iucn_url": assessment.get("url"),
            "iucn_assessment_id": assessment.get("assessment_id"),
            "iucn_year": assessment.get("year_published")
        }
    }


def wiki_call(host, params):
    """GET a MediaWiki API endpoint with retry-on-429."""

    for attempt in range(5):

        response = requests.get(
            f"https://{host}/w/api.php",
            params=params,
            headers={"User-Agent": USER_AGENT},
            timeout=30
        )

        if response.status_code == 429:
            time.sleep(2 ** attempt)
            continue

        response.raise_for_status()

        return response.json()

    response.raise_for_status()

    return None


def normalise_map(query):
    """Map each requested title to its final (redirected) title."""

    mapping = {}

    for entry in query.get("normalized", []):
        mapping[entry["from"]] = entry["to"]

    resolved = {}

    for entry in query.get("redirects", []):
        resolved[entry["from"]] = entry["to"]

    def final(title):
        title = mapping.get(title, title)
        return resolved.get(title, title)

    return final


def wiki_extracts(titles, intro):
    """Batched plaintext extracts. The API caps extracts at 20 per call."""

    result = {}

    for start in range(0, len(titles), 20):

        chunk = titles[start:start + 20]

        params = {
            "action": "query",
            "format": "json",
            "prop": "extracts",
            "explaintext": "1",
            "redirects": "1",
            "exlimit": "20",
            "titles": "|".join(chunk)
        }

        if intro:
            params["exintro"] = "1"

        data = wiki_call("en.wikipedia.org", params)

        query = data["query"]
        final = normalise_map(query)

        by_title = {page.get("title"): page for page in query["pages"].values()}

        for title in chunk:
            page = by_title.get(final(title))
            result[title] = (page or {}).get("extract")

        if start + 20 < len(titles):
            time.sleep(WIKI_DELAY)

    return result


def wiki_pageimages(titles):
    result = {}

    for start in range(0, len(titles), 50):

        chunk = titles[start:start + 50]

        params = {
            "action": "query",
            "format": "json",
            "prop": "pageimages",
            "piprop": "thumbnail|name",
            "pithumbsize": "900",
            "redirects": "1",
            "titles": "|".join(chunk)
        }

        data = wiki_call("en.wikipedia.org", params)

        query = data["query"]
        final = normalise_map(query)

        by_title = {
            page.get("title"): page
            for page in query["pages"].values()
        }

        for title in chunk:
            page = by_title.get(final(title)) or {}
            result[title] = {
                "filename": page.get("pageimage"),
                "thumbnail": (page.get("thumbnail") or {}).get("source")
            }

    return result


def norm_file(name):
    """Normalise a filename to MediaWiki display form (spaces, initial cap)."""

    name = name.replace("File:", "", 1).replace("_", " ").strip()

    if not name:
        return name

    return name[0].upper() + name[1:]


def commons_credits(filenames):
    if not filenames:
        return {}

    result = {}

    for start in range(0, len(filenames), 50):

        chunk = filenames[start:start + 50]

        params = {
            "action": "query",
            "format": "json",
            "prop": "imageinfo",
            "iiprop": "url|extmetadata",
            "titles": "|".join(f"File:{name}" for name in chunk)
        }

        data = wiki_call("commons.wikimedia.org", params)

        pages = data["query"]["pages"]

        for page in pages.values():

            title = page.get("title", "")

            info = page.get("imageinfo") or []

            if not info:
                continue

            meta = info[0].get("extmetadata", {})

            def meta_value(key):
                value = meta.get(key, {}).get("value")
                return re.sub(r"<[^>]+>", "", value).strip() if value else None

            result[norm_file(title)] = {
                "license": meta_value("LicenseShortName"),
                "artist": meta_value("Artist"),
                "url": info[0].get("url"),
                "page_url": (
                    "https://commons.wikimedia.org/wiki/File:"
                    + title.replace("File:", "", 1).replace(" ", "_")
                )
            }

    return result


def commons_thumbnails(filenames, width=1600):
    """Return a width-px thumbnail URL for each Commons filename."""

    if not filenames:
        return {}

    result = {}

    for start in range(0, len(filenames), 50):

        chunk = filenames[start:start + 50]

        params = {
            "action": "query",
            "format": "json",
            "prop": "imageinfo",
            "iiprop": "url",
            "iiurlwidth": str(width),
            "titles": "|".join(f"File:{name}" for name in chunk)
        }

        data = wiki_call("commons.wikimedia.org", params)

        for page in data["query"]["pages"].values():

            info = page.get("imageinfo") or []

            if not info:
                continue

            result[norm_file(page.get("title", ""))] = (
                info[0].get("thumburl") or info[0].get("url")
            )

    return result


def split_sentences(text):
    return [
        sentence.strip()
        for sentence in re.split(r"(?<=[.!?])\s+", text or "")
        if sentence.strip()
    ]


def first_sentences(text, count=2, limit=400):
    """Build the description from the opening sentences of the intro."""

    chosen = []

    for sentence in split_sentences(text):

        if chosen and len(" ".join(chosen + [sentence])) > limit:
            break

        chosen.append(sentence)

        if len(chosen) >= count:
            break

    return " ".join(chosen) or None


def strip_scientific_name(text, scientific_name):
    """Drop the parenthetical repeating the scientific name in a summary.

    Wikipedia intros usually open with the common name followed by the
    scientific name in brackets, e.g. "The cheetah (Acinonyx jubatus)
    is...". The scientific name is already shown under the title, so the
    bracket is redundant in the description.
    """

    if not text:
        return text

    pattern = re.compile(
        r"\s*\([^()]*" + re.escape(scientific_name) + r"[^()]*\)",
        re.IGNORECASE
    )

    cleaned = pattern.sub("", text)

    # Pronunciation templates can survive as empty brackets, e.g. "(, )".
    cleaned = re.sub(r"\s*\(\s*[^\w()]*\s*\)", "", cleaned)

    cleaned = cleaned.replace(" ,", ",").replace(" ;", ";")
    cleaned = re.sub(r"\s{2,}", " ", cleaned)

    return cleaned.strip()


def pick_fun_fact(text, description):
    """Choose one notable, non-duplicate sentence from the article intro."""

    if not text:
        return None

    description = (description or "").strip()

    keywords = (
        "largest", "smallest", "fastest", "longest", "oldest", "tallest",
        "only", "unique", "first", "record", "can ", "able to",
        "known for", "one of the"
    )

    candidates = []

    for sentence in split_sentences(text):

        if len(sentence) < 60 or len(sentence) > 260:
            continue

        if sentence in description:
            continue

        candidates.append(sentence)

    for sentence in candidates:

        lowered = sentence.lower()

        if any(word in lowered for word in keywords) or re.search(r"\d", sentence):
            return sentence

    return max(candidates, key=len) if candidates else None


def build_locations(location_codes, centroids):
    seen = set()
    points = []

    for code, label in location_codes:

        if not code or code in seen:
            continue

        seen.add(code)

        centroid = centroids.get(code)

        if not centroid:
            continue

        points.append((label, centroid[0], centroid[1]))

    if len(points) <= MAX_LOCATIONS:
        chosen = points

    else:

        step = len(points) / MAX_LOCATIONS

        chosen = [
            points[min(int(index * step), len(points) - 1)]
            for index in range(MAX_LOCATIONS)
        ]

    return [
        {"label": label, "lat": lat, "lng": lng}
        for label, lat, lng in chosen
    ]


def crop_image(path, focus=(0.5, 0.5)):
    """Center-crop an image to the 1000x800 (5:4) poster format.

    ``focus`` is the (x, y) position of the crop window within the
    scaled image, each in 0..1: (0, 0) keeps the top-left corner, (1, 1)
    the bottom-right, (0.5, 0.5) the centre. Species whose subject sits
    away from the centre can override it (see CROP_OVERRIDES).

    Uses ffmpeg so the pipeline stays dependency-free. Skipped if ffmpeg
    is not installed.
    """

    if shutil.which("ffmpeg") is None:
        return

    focus_x, focus_y = focus

    trim = TRIM_OVERRIDES.get(os.path.basename(path), 0)
    pre = f"crop=iw-{2 * trim}:ih-{2 * trim}:{trim}:{trim}," if trim else ""

    temp_path = path + ".crop.jpg"

    command = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-i", path,
        "-vf",
        pre
        + "scale=1000:800:force_original_aspect_ratio=increase,"
        f"crop=1000:800:(iw-1000)*{focus_x}:(ih-800)*{focus_y}",
        "-frames:v", "1",
        "-q:v", "2",
        temp_path
    ]

    result = subprocess.run(command, capture_output=True)

    if result.returncode == 0:
        os.replace(temp_path, path)
    elif os.path.exists(temp_path):
        os.remove(temp_path)


def download_images(titles, pageimages, credits):
    os.makedirs(IMAGE_DIR, exist_ok=True)

    images = {}

    for title in titles:

        info = pageimages.get(title) or {}
        filename = info.get("filename")
        thumbnail = info.get("thumbnail")

        if not filename or not thumbnail:
            continue

        credit = credits.get(norm_file(filename))

        if not credit:
            continue

        slug = title.lower().replace(" ", "_")
        image_name = slug + ".jpg"
        image_path = os.path.join(IMAGE_DIR, image_name)

        response = requests.get(
            thumbnail,
            headers={"User-Agent": USER_AGENT},
            timeout=60
        )

        response.raise_for_status()

        with open(image_path, "wb") as handle:
            handle.write(response.content)

        crop_image(
            image_path,
            CROP_OVERRIDES.get(image_name, (0.5, 0.5))
        )

        images[title] = {
            "image_file": image_name,
            "file": filename,
            **credit
        }

        time.sleep(0.3)

    return images


def main():
    with open(CENTROIDS_PATH, encoding="utf-8") as handle:
        centroids = json.load(handle)["centroids"]

    titles = [name for name, _ in ROSTER]

    print(f"Fetching IUCN data for {len(titles)} species...")

    iucn = {}

    for scientific_name, _ in ROSTER:

        iucn[scientific_name] = fetch_iucn(scientific_name)
        time.sleep(IUCN_DELAY)

    print("Fetching Wikipedia summaries...")

    intros = wiki_extracts(titles, intro=True)
    time.sleep(WIKI_DELAY)

    print("Fetching Wikipedia images...")

    pageimages = wiki_pageimages(titles)
    time.sleep(WIKI_DELAY)

    override_thumbs = commons_thumbnails(list(IMAGE_OVERRIDES.values()))

    for scientific_name, filename in IMAGE_OVERRIDES.items():
        pageimages[scientific_name] = {
            "filename": filename,
            "thumbnail": override_thumbs.get(norm_file(filename))
        }

    filenames = [
        info["filename"]
        for info in pageimages.values()
        if info.get("filename")
    ]

    credits = commons_credits(filenames)

    images = download_images(titles, pageimages, credits)

    print("Assembling records...")

    records = []

    for index, (scientific_name, biome) in enumerate(ROSTER):

        record = iucn[scientific_name]

        intro = intros.get(scientific_name)

        description = strip_scientific_name(
            first_sentences(intro), scientific_name
        )

        image = images.get(scientific_name)

        overrides = SPECIES_OVERRIDES.get(scientific_name, {})

        facts = FACT_OVERRIDES.get(scientific_name, {})

        record["id"] = FIRST_SPECIES_ID + index
        record["biome"] = biome
        record["description"] = description
        record["threats"] = overrides.get("threats") or record["threats"]
        record["habitat"] = overrides.get("habitat") or record["habitat"]
        record["conservation"] = (
            overrides.get("conservation")
            or record["conservation"]
            or "Conservation actions are not specified in the IUCN assessment."
        )
        record["region"] = overrides.get("region") or record["region"]
        record["population"] = (
            overrides.get("population")
            or (
                f"{record['population_trend']} (IUCN)"
                if record["population_trend"] else None
            )
        )
        record["fun_fact"] = (
            overrides.get("fun_fact") or pick_fun_fact(intro, description)
        )
        record["classification"] = facts.get("classification")
        record["diet"] = facts.get("diet")
        record["lifespan"] = facts.get("lifespan")
        record["size"] = facts.get("size")
        record["image"] = image["image_file"] if image else None

        location_override = LOCATION_OVERRIDES.get(scientific_name)

        record["locations"] = (
            [
                {"label": label, "lat": lat, "lng": lng}
                for label, lat, lng in location_override
            ]
            if location_override
            else build_locations(record["location_codes"], centroids)
        )
        record["sources"]["wikipedia_url"] = (
            "https://en.wikipedia.org/wiki/"
            + requests.utils.quote(scientific_name)
        )
        record["sources"]["image"] = image

        if record["status"] not in ("LC", "NT", "VU", "EN", "CR"):
            print(
                f"  ! {scientific_name}: status"
                f" {record['status']} outside the game's categories"
            )

        if not record["image"]:
            print(f"  ! {scientific_name}: no Commons image")

        records.append(record)

    output = {
        "source": (
            "IUCN Red List API v4 (status/taxonomy/habitat/threats/range)"
            " + English Wikipedia (description/fun_fact)"
            " + Wikimedia Commons (images)"
        ),
        "note": (
            "status, habitat, threats, conservation, range and taxonomy come"
            " from the IUCN Red List. description is from the Wikipedia"
            " introduction. population pairs an approximate estimate (from"
            " IUCN documentation or Wikipedia) with the IUCN population"
            " trend. fun_fact and region are curated to match the"
            " hand-written seed data. locations are approximate country"
            " centroids, not exact ranges. classification, diet, lifespan"
            " and size are curated approximations for the species as a"
            " whole."
        ),
        "species": records
    }

    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)

    with open(OUTPUT_PATH, "w", encoding="utf-8") as handle:
        json.dump(output, handle, indent=2, ensure_ascii=False)

    attribution = {
        "note": (
            "Data sources and licences. IUCN Red List data is CC BY-NC"
            " (non-commercial). Wikipedia text is CC BY-SA. Images are"
            " from Wikimedia Commons under the licence shown."
        ),
        "text_sources": [
            {
                "source": "IUCN Red List of Threatened Species",
                "license": "CC BY-NC",
                "url": "https://www.iucnredlist.org"
            },
            {
                "source": "Wikipedia (English)",
                "license": "CC BY-SA",
                "url": "https://en.wikipedia.org"
            }
        ],
        "images": [
            {
                "species_id": record["id"],
                "name": record["name"],
                "file": record["sources"]["image"]["image_file"],
                "source_file": record["sources"]["image"]["file"],
                "license": record["sources"]["image"]["license"],
                "artist": record["sources"]["image"]["artist"],
                "page_url": record["sources"]["image"]["page_url"]
            }
            for record in records
            if record["sources"]["image"]
        ]
    }

    with open(ATTRIBUTION_PATH, "w", encoding="utf-8") as handle:
        json.dump(attribution, handle, indent=2, ensure_ascii=False)

    print(f"\nWrote {len(records)} species to {OUTPUT_PATH}")
    print(f"Wrote attribution to {ATTRIBUTION_PATH}")


if __name__ == "__main__":
    main()
