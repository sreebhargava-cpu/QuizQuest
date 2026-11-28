"""Rebuild the editorial starter bank. First option is correct before deterministic shuffling."""
import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# world | concept | difficulty | prompt | answer | distractors (;) | explanation
ROWS = """
space|red-planet|1|Which planet is often called the Red Planet?|Mars|Venus;Earth;Neptune|Iron-rich dust gives Mars its reddish appearance.
space|largest-planet|1|Which is the largest planet in our solar system?|Jupiter|Earth;Mars;Mercury|Jupiter is a gas giant and the largest of the eight planets.
space|our-star|1|Which star is closest to Earth?|The Sun|Sirius;Polaris;Vega|Our Sun is the star at the center of the solar system.
space|earth-satellite|1|What is Earth's natural satellite called?|The Moon|Titan;Phobos;Europa|The Moon travels around Earth as its natural satellite.
space|gravity|1|What force keeps planets in orbit around the Sun?|Gravity|Friction;Magnetism alone;Air pressure|Gravity attracts objects with mass toward each other.
space|planet-count|1|How many planets are in our solar system?|8|6;9;12|The solar system has eight planets. Pluto is classified as a dwarf planet.
space|closest-sun|2|Which planet orbits closest to the Sun?|Mercury|Venus;Earth;Mars|Mercury follows the innermost planetary orbit.
space|hottest-planet|2|Which planet has the hottest average surface temperature?|Venus|Mercury;Mars;Jupiter|Venus has a thick atmosphere that traps heat very effectively.
space|saturn-rings|2|What are Saturn's bright rings mostly made of?|Ice particles|Liquid lava;Wood;Clouds of oxygen|Saturn's rings contain many pieces of ice, along with rock and dust.
space|galaxy-name|2|What is the name of the galaxy containing our solar system?|Milky Way|Andromeda;Triangulum;Whirlpool|The Milky Way is a galaxy containing billions of stars, including the Sun.
space|light-source|2|Why can we see the Moon shining at night?|It reflects sunlight|It makes its own sunlight;It burns like a star;It is a giant light bulb|The Moon reflects light from the Sun rather than producing its own visible light.
space|earth-rotation|2|What mainly causes day and night on Earth?|Earth rotating|The Moon rotating;Clouds moving;The Sun circling Earth|As Earth rotates, different parts face toward and away from the Sun.
space|light-year|3|A light-year is a unit of what?|Distance|Time;Temperature;Mass|A light-year is the distance light travels in a year.
space|asteroid-belt|3|The main asteroid belt lies between which planets?|Mars and Jupiter|Earth and Mars;Jupiter and Saturn;Venus and Earth|Most main-belt asteroids orbit between Mars and Jupiter.
space|tilted-planet|3|Which planet rotates almost on its side?|Uranus|Mars;Jupiter;Mercury|Uranus has an extreme axial tilt compared with most planets.
space|solar-eclipse|3|What passes between Earth and the Sun during a solar eclipse?|The Moon|Mars;Venus;Jupiter|A solar eclipse happens when the Moon blocks our view of the Sun.
space|comet-tail|3|A comet's gas tail generally points in which direction?|Away from the Sun|Toward the Sun;Always toward Earth;Always behind its orbit|The solar wind pushes a comet's ion tail away from the Sun.
space|moon-footprints|3|Why can footprints last so long on the Moon?|There is no wind or rain|The ground repairs them;The Moon never moves;Moon dust is magnetic|With almost no atmosphere, the Moon has no weather to quickly erase footprints.
animals|mammal-milk|1|Which group of animals feeds its young with milk?|Mammals|Reptiles;Insects;Fish|Mammals have glands that produce milk for their young.
animals|butterfly-start|1|What does a caterpillar become after metamorphosis?|A butterfly or moth|A beetle;A dragonfly;A spider|Caterpillars are the larval stage of butterflies and moths.
animals|penguin-flight|1|Which of these birds cannot fly through the air?|Penguin|Eagle;Sparrow;Swallow|Penguins use their flipper-like wings to swim rather than fly.
animals|insect-legs|1|How many legs does an adult insect have?|6|4;8;10|Adult insects have three pairs of legs attached to the thorax.
animals|fish-gills|1|What do most fish use to take oxygen from water?|Gills|Fur;Wings;A beak|Gills allow fish to absorb dissolved oxygen from water.
animals|plant-eater|1|What is an animal that mainly eats plants called?|Herbivore|Carnivore;Predator;Parasite|Herbivores eat plants, while carnivores eat other animals.
animals|largest-animal|2|Which is the largest animal known to have lived?|Blue whale|African elephant;Giraffe;Whale shark|Blue whales are larger than any other animal known from the fossil record.
animals|octopus-arms|2|How many arms does an octopus have?|8|6;10;12|An octopus has eight arms lined with suckers.
animals|bat-mammal|2|Which of these animals is a mammal capable of powered flight?|Bat|Flying squirrel;Penguin;Ostrich|Bats are the only mammals that can sustain powered flight.
animals|frog-amphibian|2|Which animal is an amphibian?|Frog|Lizard;Crocodile;Tortoise|Frogs are amphibians. Many begin life as aquatic tadpoles.
animals|bee-pollination|2|When a bee carries pollen between flowers, it helps with what?|Pollination|Evaporation;Erosion;Hibernation|Pollination helps flowering plants reproduce.
animals|camouflage|2|What is it called when an animal blends into its surroundings?|Camouflage|Migration;Digestion;Metamorphosis|Camouflage can help an animal hide from predators or prey.
animals|echolocation|3|What is the name for finding objects using echoes?|Echolocation|Photosynthesis;Hibernation;Pollination|Many bats and toothed whales use reflected sounds to locate objects.
animals|food-web|3|In a food chain, what is a green plant usually called?|A producer|A primary carnivore;A decomposer;An apex predator|Plants are producers because they make food using energy from sunlight.
animals|vertebrate|3|What feature makes an animal a vertebrate?|A backbone|Six legs;A shell;A pair of wings|Vertebrates have a vertebral column, also called a backbone.
animals|coral-animal|3|Corals belong to which group of living things?|Animals|Plants;Fungi;Bacteria|Coral polyps are small animals that can build large reef structures.
animals|marsupial|3|Which animal carries its young in a pouch?|Kangaroo|Tiger;Polar bear;Dolphin|Kangaroos are marsupials. Their young continue developing in a pouch.
animals|spider-group|3|Spiders belong to which animal group?|Arachnids|Insects;Amphibians;Mollusks|Spiders are arachnids and have eight legs, unlike six-legged insects.
science|water-freeze|1|At normal air pressure, water freezes at what temperature?|0°C|10°C;50°C;100°C|Pure water freezes at zero degrees Celsius under standard conditions.
science|sense-smell|1|Which body part is mainly used to smell?|Nose|Elbow;Knee;Tongue|Smell receptors in the nose detect chemicals in the air.
science|magnet|1|Which of these materials is strongly attracted to a magnet?|Iron|Wood;Glass;Plastic|Iron is a ferromagnetic material, so magnets can attract it strongly.
science|solid-shape|1|Which state of matter has its own fixed shape?|Solid|Liquid;Gas;Water vapor|A solid keeps its shape unless a force changes it.
science|sunlight-plants|1|What energy source do most green plants use to make food?|Sunlight|Moonlight alone;Sound;Wind alone|Most green plants use light energy for photosynthesis.
science|heart-job|1|What does the heart pump around the body?|Blood|Air;Food;Saliva|The heart pumps blood through blood vessels to carry oxygen and nutrients.
science|water-boil|2|At sea level, pure water boils at about what temperature?|100°C|0°C;25°C;50°C|Water boils near 100 degrees Celsius at standard atmospheric pressure.
science|water-gas|2|What is the gas form of water called?|Water vapor|Steam dust;Liquid ice;Oxygen only|Water vapor is water in its gaseous state and is invisible.
science|carbon-dioxide|2|Which gas do plants take in for photosynthesis?|Carbon dioxide|Helium;Neon;Hydrogen|Plants use carbon dioxide and water to make sugars during photosynthesis.
science|evaporation|2|What is the change from a liquid to a gas called?|Evaporation|Freezing;Melting;Condensation|During evaporation, molecules leave the liquid surface and enter the gas phase.
science|sound-vacuum|2|Why can sound not travel through a perfect vacuum?|There are no particles to carry vibrations|It is too dark;It is always too cold;Gravity stops it|Sound is a vibration that needs a medium such as air, water, or a solid.
science|oxygen-breathe|2|Which gas from the air do our cells need for respiration?|Oxygen|Helium;Neon;Methane|Cells use oxygen to release usable energy from food.
science|atom-center|3|What is the central part of an atom called?|Nucleus|Membrane;Orbit;Cell wall|The nucleus contains protons and, in most atoms, neutrons.
science|ph-neutral|3|What pH is neutral for pure water at about 25°C?|7|1;4;14|A pH of seven is neutral at around room temperature.
science|electrical-conductor|3|Which material is a good electrical conductor?|Copper|Rubber;Dry wood;Glass|Copper lets electric charge move easily and is widely used in wires.
science|renewable|3|Which energy source is renewable?|Wind|Coal;Crude oil;Natural gas|Wind is continually replenished by natural processes.
science|light-refraction|3|What is the bending of light as it passes between materials called?|Refraction|Evaporation;Friction;Magnetism|Light can change direction when it enters a material where it travels at a different speed.
science|cell-unit|3|What is the basic structural unit of living things?|Cell|Atom only;Organ;Ecosystem|Living organisms consist of one or more cells.
world|largest-ocean|1|Which is the largest ocean on Earth?|Pacific Ocean|Atlantic Ocean;Indian Ocean;Arctic Ocean|The Pacific is the largest and deepest ocean basin.
world|earth-shape|1|Earth is approximately what shape?|A sphere|A flat square;A cube;A pyramid|Earth is almost spherical, with a small bulge around the equator.
world|compass-east|1|On a compass, which direction is opposite west?|East|North;South;Northwest|East and west are opposite compass directions.
world|india-capital|1|What is the capital of India?|New Delhi|Mumbai;Chennai;Kolkata|New Delhi is India's national capital.
world|egypt-pyramids|1|The pyramids of Giza are in which country?|Egypt|Greece;Mexico;India|The Giza pyramids stand near Cairo in Egypt.
world|frozen-continent|1|Which continent surrounds the South Pole?|Antarctica|Asia;Europe;Australia|Antarctica is the icy continent at Earth's southern end.
world|largest-continent|2|Which continent is the largest by land area?|Asia|Europe;Africa;South America|Asia is the largest continent by land area.
world|japan-capital|2|What is the capital of Japan?|Tokyo|Kyoto;Osaka;Seoul|Tokyo is Japan's capital city.
world|equator|2|What imaginary line divides Earth into northern and southern halves?|Equator|Prime Meridian;Arctic Circle;Tropic of Capricorn|The equator marks zero degrees latitude.
world|amazon-continent|2|Most of the Amazon rainforest lies on which continent?|South America|Africa;Asia;Europe|The Amazon rainforest covers a large area of South America.
world|sahara|2|On which continent is the Sahara Desert?|Africa|Asia;Australia;Europe|The Sahara stretches across much of northern Africa.
world|everest-range|2|Mount Everest is part of which mountain range?|Himalayas|Alps;Andes;Rockies|Everest is in the Himalayas, on the border between Nepal and China.
world|latitude|3|Latitude measures distance in degrees north or south of what?|The equator|The Prime Meridian;The North Pole;The International Date Line|Lines of latitude run parallel to the equator.
world|meridian|3|The Prime Meridian passes through which London district?|Greenwich|Camden;Chelsea;Brixton|The Greenwich meridian is the reference for zero degrees longitude.
world|canal|3|Which canal connects the Atlantic and Pacific oceans?|Panama Canal|Suez Canal;Corinth Canal;Kiel Canal|The Panama Canal crosses the Isthmus of Panama.
world|andes|3|The Andes run along the western side of which continent?|South America|North America;Africa;Europe|The Andes extend along South America's western edge.
world|tectonic|3|What are the large moving pieces of Earth's outer shell called?|Tectonic plates|Cloud banks;Ocean tides;Magnetic poles|Earth's outer shell is divided into slowly moving tectonic plates.
world|map-scale|3|A map scale says 1 cm = 10 km. What does 3 cm represent?|30 km|3 km;13 km;300 km|Multiply the map distance by the scale: three times ten is thirty.
sports|soccer-feet|1|In association football, outfield players mainly move the ball using what?|Their feet|Their hands;A bat;A racket|Outfield football players mainly use their feet to pass, control, and shoot.
sports|basketball-hoop|1|In basketball, where do players try to put the ball?|A raised hoop|A ground hole;A net on the ground;A goal under water|Basketball points are scored by sending the ball through the opponent's hoop.
sports|tennis-tool|1|What do tennis players use to hit the ball?|Racket|Bat;Club;Stick with a curved blade|A tennis racket has a frame and strings for striking the ball.
sports|swimming-pool|1|Which sport includes freestyle and backstroke?|Swimming|Cycling;Archery;Gymnastics|Freestyle and backstroke are swimming events.
sports|cycling|1|Which sport uses a bicycle?|Cycling|Rowing;Fencing;Skiing|Cyclists power a bicycle using pedals.
sports|fair-play|1|Which action is an example of good sportsmanship?|Helping an opponent who fell|Cheating to win;Insulting a teammate;Ignoring every rule|Good sportsmanship includes respect and care for other players.
sports|soccer-team|2|How many players per team start a standard association football match?|11|5;7;15|A standard football team starts with eleven players, including a goalkeeper.
sports|cricket-wickets|2|In cricket, a wicket has how many upright stumps?|3|2;4;5|A wicket consists of three stumps with two bails on top.
sports|basketball-free|2|How many points is a successful basketball free throw worth?|1|2;3;4|Each successful free throw scores one point.
sports|badminton|2|What do badminton players hit over the net?|Shuttlecock|Hockey puck;Cricket ball;Discus|Badminton uses a shuttlecock, which slows quickly because of air resistance.
sports|marathon|2|What is the official marathon distance?|42.195 km|10 km;21 km;50 km|A marathon is officially 42.195 kilometres long.
sports|olympic-rings|2|How many interlocking rings are in the Olympic symbol?|5|3;4;6|The Olympic symbol consists of five interlocking rings.
sports|tennis-love|3|In tennis scoring, what does 'love' mean?|Zero points|One point;A tied set;Match point|Love is the tennis term for a score of zero.
sports|cricket-six|3|In cricket, how many runs are scored when a fair hit crosses the boundary without bouncing?|6|2;4;8|A fair hit over the boundary on the full scores six runs.
sports|volleyball-team|3|How many players per team are on court in indoor volleyball?|6|4;5;9|Standard indoor volleyball has six players per team on court.
sports|triathlon|3|Which three activities make up a standard triathlon?|Swimming, cycling, running|Rowing, boxing, jumping;Tennis, skiing, running;Cycling, fencing, diving|A standard triathlon combines swimming, cycling, and running, in that order.
sports|fencing|3|Which of these is a weapon used in sport fencing?|Foil|Javelin;Discus;Bow|Foil, epee, and sabre are the three weapons of modern sport fencing.
sports|relay|3|What do runners pass to teammates in a standard track relay?|Baton|Racket;Ball;Flag|A relay baton is passed between runners within an exchange zone.
brain|add|1|What is 7 + 5?|12|10;11;13|Adding five to seven gives twelve.
brain|triangle|1|How many sides does a triangle have?|3|2;4;5|Every triangle has exactly three straight sides.
brain|double|1|What is double 9?|18|16;19;27|Doubling a number means adding it to itself.
brain|sequence-two|1|What comes next: 2, 4, 6, 8, ...?|10|9;11;12|Each number in this sequence increases by two.
brain|half|1|What is half of 20?|10|5;15;40|Dividing twenty into two equal groups gives ten in each group.
brain|odd|1|Which of these numbers is odd?|7|2;4;8|An odd number cannot be divided into two equal whole-number groups.
brain|multiply|2|What is 6 × 7?|42|36;48;49|Six groups of seven make forty-two.
brain|fraction|2|Which fraction is equal to one half?|2/4|1/4;3/4;2/3|Dividing the top and bottom of two fourths by two gives one half.
brain|square-perimeter|2|A square has sides of 5 cm. What is its perimeter?|20 cm|10 cm;15 cm;25 cm|A square has four equal sides, so its perimeter is four times five.
brain|time|2|How many minutes are in two and a half hours?|150|120;130;180|Two hours is 120 minutes, and half an hour adds 30 minutes.
brain|right-angle|2|How many degrees are in a right angle?|90|45;180;360|A right angle is a quarter of a full turn.
brain|place-value|2|In the number 352, what value does the digit 5 represent?|50|5;500;0.5|The five is in the tens position, so it represents fifty.
brain|prime|3|Which of these numbers is prime?|13|9;15;21|Thirteen has exactly two positive divisors: one and itself.
brain|percent|3|What is 25% of 80?|20|15;25;40|Twenty-five percent is one quarter, and a quarter of eighty is twenty.
brain|triangle-angle|3|What is the sum of the interior angles of a flat triangle?|180°|90°;270°;360°|In plane geometry, the three interior angles of a triangle total 180 degrees.
brain|probability|3|A fair six-sided die is rolled. What is the chance of rolling a 6?|1 in 6|1 in 2;1 in 3;5 in 6|A fair die has six equally likely outcomes and only one is a six.
brain|sequence-square|3|What comes next: 1, 4, 9, 16, ...?|25|20;24;32|These are square numbers: one squared through five squared.
brain|average|3|What is the mean of 4, 6, and 8?|6|4;7;18|The mean is the sum divided by the count: eighteen divided by three is six.
""".strip()

SOURCES = {
    "space": ("NASA Science · Solar System", "https://science.nasa.gov/solar-system/"),
    "animals": ("Smithsonian National Zoo · Animals", "https://nationalzoo.si.edu/animals"),
    "science": ("OpenStax · Biology and Chemistry", "https://openstax.org/subjects/science"),
    "world": ("National Geographic · Education", "https://education.nationalgeographic.org/"),
    "sports": ("Olympics · Sports", "https://www.olympics.com/en/sports/"),
    "brain": ("OpenStax · Prealgebra", "https://openstax.org/details/books/prealgebra-2e"),
}
TOPICS = {"space": "Our universe", "animals": "Living world", "science": "Everyday science", "world": "Our planet", "sports": "Rules and teamwork", "brain": "Numbers and patterns"}


def main():
    bank = []
    for row in ROWS.splitlines():
        world, concept, difficulty, prompt, answer, others, explanation = row.split("|")
        options = [answer, *others.split(";")]
        random.Random(concept).shuffle(options)
        title, url = SOURCES[world]
        bank.append(dict(id=f"seed-{world}-{concept}", world=world, topic=TOPICS[world], concept_id=f"{world}:{concept}", difficulty=int(difficulty), prompt=prompt, options=options, answer=options.index(answer), explanation=explanation, fact=explanation, source_url=url, source_title=title, checked_on="2026-11-28", age_min=6, age_max=15))
    target = ROOT / "quizquest" / "data" / "questions.json"
    target.parent.mkdir(exist_ok=True)
    target.write_text(json.dumps(bank, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Built {len(bank)} starter questions")


if __name__ == "__main__":
    main()
