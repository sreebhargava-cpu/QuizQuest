"""Build the 200-question starter pack, retaining legacy IDs and exposure history."""
import json
import random

from build_seed import ROOT, SOURCES, TOPICS


EXTRA = """
space|neptune-order|1|Which planet is farthest from the Sun among the eight planets?|Neptune|Mercury;Earth;Saturn|Neptune is the outermost of the eight planets.
space|earth-order|1|Earth is which planet from the Sun?|Third|First;Second;Fifth|Earth orbits between Venus and Mars.
space|orbit-name|1|What is the name for the path a planet follows around a star?|Orbit|Crater;Axis;Atmosphere|An orbit is a body's path around another body.
space|astronaut|1|What do we call a person trained to travel in space?|Astronaut|Geologist;Botanist;Cartographer|Astronauts train for space missions.
space|telescope-use|1|Which instrument helps us observe distant objects in space?|Telescope|Thermometer;Microscope;Barometer|Telescopes collect light from distant objects.
space|moon-craters|1|Many round hollows on the Moon were formed by what?|Impacts from space rocks|Ocean waves;Tree roots;Rainstorms|Space-rock impacts leave craters on the Moon.
space|pluto-class|2|Pluto is classified as what kind of object?|Dwarf planet|Star;Comet;Galaxy|Pluto is a dwarf planet in our solar system.
space|rocky-planets|2|Which group contains only rocky inner planets?|Mercury, Venus, Earth, Mars|Jupiter, Saturn, Uranus, Neptune;Earth, Jupiter, Saturn, Mars;Neptune, Venus, Uranus, Earth|The four inner planets have rocky surfaces.
space|jupiter-spot|2|Jupiter's Great Red Spot is a giant what?|Storm|Mountain;Volcano;Ocean|The Great Red Spot is a long-lived atmospheric storm.
space|venus-spin|2|Which planet rotates in the opposite direction to Earth?|Venus|Mars;Jupiter;Neptune|Venus rotates in a retrograde direction.
space|star-color|2|Which star color generally indicates a hotter surface?|Blue|Red;Orange;Yellow|Blue stars generally have hotter surfaces than red stars.
space|sun-energy|3|What process releases energy in the Sun's core?|Nuclear fusion|Evaporation;Rusting;Freezing|Fusion combines light atomic nuclei and releases energy.
space|iss-orbit|2|The International Space Station orbits which planet?|Earth|Mars;Venus;Jupiter|The space station travels in low Earth orbit.
space|meteoroid-ground|3|What do we call a space rock that reaches Earth's ground?|Meteorite|Nebula;Galaxy;Constellation|A meteorite survives passage through the atmosphere.
space|constellation|2|What is a named pattern of stars seen from Earth called?|Constellation|Asteroid;Crater;Satellite|Constellations identify areas and apparent star patterns in the sky.
space|seasons-tilt|3|What mainly causes Earth's seasons?|Its tilted axis as it orbits the Sun|Changes in the Sun's size;The Moon blocking sunlight;Ocean salt|Earth's axial tilt changes sunlight angles and day lengths during its orbit.
animals|giraffe-neck|1|Which animal is famous for its very long neck?|Giraffe|Zebra;Otter;Rabbit|A giraffe's neck helps it reach high leaves.
animals|panda-food|1|What makes up most of a giant panda's diet?|Bamboo|Fish;Grasshoppers;Seaweed|Giant pandas eat mostly bamboo.
animals|turtle-shell|1|Which animal has a protective shell attached to its skeleton?|Turtle|Frog;Rabbit;Salmon|A turtle's shell includes parts of its skeleton.
animals|bird-feathers|1|Which covering is unique to birds among living animals?|Feathers|Fur;Scales;Smooth skin|All living birds have feathers.
animals|snake-legs|1|How many legs does a snake have?|Zero|Two;Four;Six|Snakes move without legs.
animals|otter-group|2|An otter belongs to which animal group?|Mammals|Amphibians;Birds;Insects|Otters are mammals with fur that nurse their young.
animals|elephant-trunk|1|An elephant's trunk combines its nose with which body part?|Upper lip|Tail;Ear;Foot|The trunk is an extended nose and upper lip.
animals|carnivore|2|What is an animal that mainly eats other animals called?|Carnivore|Herbivore;Producer;Pollinator|Carnivores obtain food by eating other animals.
animals|omnivore|2|What do we call an animal that eats both plants and animals?|Omnivore|Herbivore;Carnivore only;Producer|Omnivores eat foods from both groups.
animals|invertebrate|2|Which animal has no backbone?|Earthworm|Trout;Eagle;Lizard|Earthworms are invertebrates.
animals|tadpole|1|A young frog living in water is called what?|Tadpole|Chick;Cub;Calf|A tadpole develops into an adult frog through metamorphosis.
animals|reptile-scales|2|Which group includes snakes, lizards, and crocodiles?|Reptiles|Amphibians;Birds;Mammals|These animals are reptiles with scaly skin.
animals|migration|2|What is a regular seasonal journey made by some animals called?|Migration|Germination;Erosion;Condensation|Migration moves animals between seasonal habitats.
animals|nocturnal|2|What word describes animals most active at night?|Nocturnal|Aquatic;Diurnal;Herbivorous|Nocturnal animals are active mainly at night.
animals|lion-group|2|What is a social group of lions called?|Pride|School;Colony;Pod|Lions can live in social groups called prides.
animals|tiger-pattern|1|Which pattern is typical of a tiger's coat?|Stripes|Large spots;Plain white fur;A checkerboard|A tiger's stripes help break up its outline.
science|liquid-shape|1|What happens to a liquid's shape when poured into a different cup?|It takes the cup's shape|It stays a rigid cube;It always becomes gas;It disappears|Liquids flow and take the shape of their container.
science|gas-space|2|Which state of matter expands to fill its container?|Gas|Solid;Crystal;Ice|A gas spreads through the available space.
science|condensation|2|Water vapor changing into liquid water is called what?|Condensation|Evaporation;Melting;Sublimation|Condensation changes gas into liquid.
science|melting|1|What do we call ice changing into liquid water?|Melting|Freezing;Condensing;Rusting|Melting changes a solid into a liquid.
science|friction|2|Which force resists two surfaces sliding past each other?|Friction|Buoyancy;Magnetism;Gravity only|Friction opposes sliding motion between surfaces.
science|transparent|1|Which material lets you clearly see objects through it?|Clear glass|Wood;Brick;Cardboard|Clear glass transmits visible light.
science|shadow|1|A shadow forms when an opaque object does what?|Blocks light|Makes sound;Absorbs water;Creates wind|Opaque objects block light and cast shadows.
science|thermometer|1|Which instrument measures temperature?|Thermometer|Ruler;Balance;Compass|A thermometer measures temperature.
science|circuit|2|A simple electric circuit needs which kind of path for current to flow?|A closed path|A broken path;A path made only of air;No connection to a source|A closed circuit lets electric current flow.
science|insulator|2|Which material is usually an electrical insulator?|Rubber|Copper;Aluminum;Silver|Rubber resists the flow of electric current.
science|plant-roots|1|Which plant part usually absorbs water from soil?|Roots|Flowers;Petals;Fruit|Roots take up water and dissolved minerals.
science|chlorophyll|3|Which pigment helps plants absorb light and makes many leaves green?|Chlorophyll|Melanin;Hemoglobin;Starch|Chlorophyll absorbs light used in photosynthesis.
science|lungs|1|Which organs exchange oxygen and carbon dioxide with the air?|Lungs|Stomach;Kidneys;Bones|Lungs exchange gases during breathing.
science|lever|2|A seesaw is an example of which simple machine?|Lever|Pulley;Screw;Wedge|A seesaw pivots around a support called a fulcrum.
science|water-formula|3|What is water's chemical formula?|H2O|CO2;O2;NaCl|A water molecule contains two hydrogen atoms and one oxygen atom.
world|north-opposite|1|Which compass direction is opposite north?|South|East;West;Northeast|North and south are opposite directions.
world|island|1|Land surrounded by water on all sides is called what?|Island|Peninsula;Valley;Plateau|An island is entirely surrounded by water.
world|peninsula|2|Land surrounded by water on most sides but joined to a mainland is a what?|Peninsula|Island;Trench;Archipelago|A peninsula remains connected to a larger landmass.
world|archipelago|2|What is a group of islands called?|Archipelago|Canyon;Glacier;Delta|An archipelago is a group or chain of islands.
world|river-mouth|2|Where a river enters a sea or lake is called its what?|Mouth|Source;Summit;Ridge|A river's mouth is where it flows into another body of water.
world|river-source|2|The place where a river begins is its what?|Source|Mouth;Coast;Estuary|A river starts at its source.
world|glacier|2|What is a large, slowly moving mass of land ice called?|Glacier|Sand dune;Volcano;Reef|Glaciers form from accumulated snow compressed into ice.
world|volcano|1|Which landform can erupt lava and ash?|Volcano|Delta;Valley;Beach|A volcano provides an opening for magma to reach the surface.
world|valley|1|What is a low area between hills or mountains called?|Valley|Summit;Plateau;Cliff|Valleys are lower areas between higher ground.
world|plateau|2|What is a broad area of relatively flat land raised above nearby land?|Plateau|Trench;Bay;Delta|A plateau is an elevated flat area.
world|desert-rain|2|What defines a desert climate?|Very little precipitation|Always very hot weather;Permanent darkness;Very high rainfall|Deserts receive very little precipitation and can be hot or cold.
world|map-key|1|Which map feature explains what its symbols mean?|Key or legend|Border;Title only;Compass needle|A map legend explains symbols and colors.
world|southern-ocean|2|Which ocean surrounds Antarctica?|Southern Ocean|Arctic Ocean;Indian Ocean only;Atlantic Ocean only|The Southern Ocean surrounds Antarctica.
world|arctic-location|1|The Arctic region surrounds which pole?|North Pole|South Pole;Both poles equally;Neither pole|The Arctic is Earth's northern polar region.
world|erosion|3|What process transports weathered rock and soil by wind, water, or ice?|Erosion|Condensation;Germination;Photosynthesis|Erosion moves weathered material from one place to another.
sports|archery-bow|1|Which piece of equipment launches an arrow in archery?|Bow|Racket;Oar;Club|An archer draws a bow to launch an arrow.
sports|rowing-oars|1|Rowers propel their boats using what?|Oars|Ski poles;Bats;Bows|Rowers use oars to push against the water.
sports|ice-hockey-puck|1|What object do ice hockey players try to shoot into the goal?|Puck|Shuttlecock;Baton;Discus|Ice hockey is played with a puck.
sports|javelin-object|2|Which athletics event involves throwing a long spear-like implement?|Javelin throw|Long jump;Hammer throw;Pole vault|A javelin is a long implement thrown for distance.
sports|discus-object|2|Which throwing event uses a flat circular implement?|Discus throw|Javelin throw;Shot put;High jump|A discus is a circular throwing implement.
sports|table-tennis|1|Which sport uses a small paddle and a table divided by a net?|Table tennis|Rugby;Archery;Rowing|Table tennis is played across a net on a table.
sports|equestrian|2|Equestrian events involve riding which animal?|Horse|Camel;Elephant;Dolphin|Equestrian sport involves horses and riders.
sports|curling-stone|2|In curling, players slide what along the ice?|Stones|Footballs;Bats;Javelins|Curling stones slide toward a target on the ice.
sports|water-polo|2|Which team sport is played in a pool with a ball and goals?|Water polo|Ice hockey;Handball;Baseball|Water polo combines swimming with passing and shooting a ball.
sports|pole-vault|2|Which event uses a flexible pole to clear a high bar?|Pole vault|Discus throw;Triple jump;Sprint|Pole vaulters use a pole to help clear a high bar.
sports|gymnastics-beam|2|A balance beam is used in which sport?|Gymnastics|Cycling;Badminton;Rowing|The balance beam is a gymnastics apparatus.
sports|skiing-snow|1|In alpine skiing, athletes travel downhill on what?|Skis|Oars;Roller skates;Surfboards|Alpine skiers descend snow-covered slopes on skis.
sports|surfing-wave|1|Surfers use a board to ride what?|Ocean waves|Sand dunes;Ice sheets;Railway tracks|Surfers ride breaking water waves.
sports|climbing-holds|2|In sport climbing, athletes use their hands and feet to move between what?|Holds|Wickets;Bases;Hoops|Climbers use holds to ascend a route.
sports|baseball-glove|1|Which equipment helps a baseball fielder catch the ball?|Glove|Racket;Bow;Ski|Fielders use gloves to catch baseballs.
brain|subtract|1|What is 19 minus 8?|11|9;12;27|Subtracting eight from nineteen leaves eleven.
brain|divide|1|What is 24 divided by 6?|4|3;6;18|Four groups of six make twenty-four.
brain|rectangle-area|2|A rectangle is 6 cm long and 4 cm wide. What is its area?|24 square cm|10 square cm;20 square cm;48 square cm|Multiply length by width to find rectangle area.
brain|cube-faces|2|How many square faces does a cube have?|6|4;8;12|A cube has six square faces.
brain|pentagon|1|How many sides does a pentagon have?|5|4;6;8|A pentagon is a five-sided polygon.
brain|hexagon|1|How many sides does a hexagon have?|6|5;7;8|A hexagon has six sides.
brain|kilometer|2|How many meters are in one kilometer?|1000|10;100;10000|The prefix kilo means one thousand.
brain|quarter-hour|1|How many minutes are in a quarter of an hour?|15|10;20;25|One fourth of sixty minutes is fifteen.
brain|decimal-half|2|Which decimal equals one half?|0.5|0.05;0.2;1.5|One divided by two equals zero point five.
brain|negative-add|3|What is -3 + 8?|5|2;6;11|Moving eight steps up from negative three reaches five.
brain|order-operations|3|What is 2 + 3 × 4 using standard operation order?|14|20;24;9|Multiply three by four before adding two.
brain|symmetry-square|3|How many lines of symmetry does a square have?|4|1;2;8|A square has two diagonal and two midline symmetry axes.
brain|ratio|3|There are 2 red beads for every 3 blue beads. With 4 red beads, how many blue beads are needed?|6|3;5;8|Doubling both parts of a two-to-three ratio gives four-to-six.
brain|triangle-perimeter|2|A triangle has sides 3 cm, 4 cm, and 5 cm. What is its perimeter?|12 cm|7 cm;10 cm;15 cm|Add all three side lengths to find perimeter.
brain|simple-equation|3|If x + 7 = 15, what is x?|8|7;15;22|Subtract seven from both sides to get eight.
""".strip()


def main():
    data = ROOT / "quizquest" / "data"
    bank = json.loads((data / "questions.json").read_text(encoding="utf-8"))
    for row in EXTRA.splitlines():
        world, concept, difficulty, prompt, answer, others, explanation = row.split("|")
        options = [answer, *others.split(";")]
        random.Random(concept).shuffle(options)
        title, url = SOURCES[world]
        bank.append(dict(id=f"seed-{world}-{concept}", world=world, topic=TOPICS[world], concept_id=f"{world}:{concept}", difficulty=int(difficulty), prompt=prompt, options=options, answer=options.index(answer), explanation=explanation, fact=explanation, source_url=url, source_title=title, checked_on="2026-11-28", age_min=6, age_max=15))
    assert len(bank) == 200, len(bank)
    assert len({q["concept_id"] for q in bank}) == 200
    (data / "starter_questions.json").write_text(json.dumps(bank, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("Built 200 starter questions")


if __name__ == "__main__":
    main()
