# The judge against the hand reviews, judge-v1

1398 rows the sweeps called new: 766 the reviews kept, 632 they left out.

| model | left-out rows it would publish | kept rows it would publish | kept rows left in doubt | kept rows it would reject | no answer | cost of the run | per 1,000 rows |
| --- | --- | --- | --- | --- | --- | --- | --- |
| claude-haiku-5-5 | 68 (11%) | 548 (72%) | 205 (27%) | 13 (2%) | 0 | $0.17 | $0.12 |
| claude-sonnet-5-6 | 79 (12%) | 684 (89%) | 77 (10%) | 5 (1%) | 0 | $2.16 | $1.54 |

## claude-haiku-5-5

71 calls, 0 failed, 371,989 tokens read, 274,015 written.

Its doubts, by code: date 148, weak_source 68, other 59, no_real_hall 25, no_named_night 22, not_music 22, wrong_town 18, other_town 3, twin 3.

Left-out rows it would publish (68):

- San Francisco: Kim Petras: De-Tour w/Cece Natalie | The Midway (San Francisco) | 2026-12-16
- San Francisco: Baby Snufkin + Bela Ruino + Lunar Mistake | Ivy Room (Albany) | 2026-12-18
- San Francisco: Cristoph, Almas b2b Pathfynder | Audio (San Francisco) | 2026-12-18
- San Francisco: Sam Feldt | Pure Nightclub (Sunnyvale) | 2026-12-18
- San Francisco: Bryce Alakai | Pure Nightclub (Sunnyvale) | 2026-12-19
- San Francisco: Justice (DJ Set) | Shed A At Pier 48 (San Francisco) | 2026-12-30
- San Francisco: Jamie Xx w/ Honey Dijon, 3kelves b2b Dylan C. Greene | Shed A At Pier 48 (San Francisco) | 2026-12-31
- San Francisco: Le Youth, Maj | Hotel Via (San Francisco) | 2026-12-31
- San Francisco: Breakbot & Irfane + Never Dull | The Foundry (San Francisco) | 2026-12-31
- San Francisco: Four Tet w/ Hagop Tchaparian | Shed A At Pier 48 (San Francisco) | 2027-01-02
- San Francisco: Rufus Du Sol, Dixon b2b Jimi Jules, Julya Karma, Riche | Pier 80 Warehouse (San Francisco) | 2027-01-03
- San Francisco: Com Truise b2b Matthew Dear | The Independent (San Francisco) | 2027-01-08
- San Francisco: Milk & Bone | Rickshaw Stop (San Francisco) | 2026-12-18
- San Francisco: Monkey Safari | Hotel Via (San Francisco) | 2026-12-20
- Marseille: Mad Rey B2b Mezigue : All Night Long | Petit Cab (Marseille) | 2026-12-18
- Marseille: PærishMirabelle | Le Molotov (Marseille) | 2027-01-31
- Marseille: The Sounds Of Soul And Gospel Music Tour | Eglise Saint-Jean-de-Malte (Marseille) | 2026-12-30
- Marseille: Luca Belluco @ Danceteria | Danceteria (Marseille) | 2026-12-31
- Marseille: Charlie Winston + Sorosoro | L'Eden (Marseille) | 2026-12-19
- Marseille: Oldelaf - Saint-Valentin | L'Usine (Marseille) | 2026-12-17
- Marseille: Jérôme Anthony - Moi, Cloclo, Delpech, Dassin, et les Autres… | Le Galet (Marseille) | 2026-12-19
- Marseille: K-Pop Forever ! | Le Dôme (Marseille) | 2026-12-28
- Marseille: SPRAY 2k27 - Jardins Suspendus & L'Aérosol | L’Aérosol Marseille (Marsella) | 2026-12-31
- Marseille: PH4 Records présente NO ESCAPE NYE THE GRAND FINAL | La Plateforme (Marsella) | 2026-12-31
- Marseille: FEU! CHATTERTON | Le Dôme (Marseille) | 2026-12-18
- Marseille: FEU! CHATTERTON | Le Dôme (Marseille) | 2026-12-28
- Marseille: FEU! CHATTERTON | Le Dôme (Marseille) | 2027-01-08
- Marseille: NINHO ANNONCE LE QUATTRO TOUR | Le Dôme (Marseille) | 2027-02-11
- Marseille: CHRISTOPHE MAÉ | Le Dôme (Marseille) | 2027-04-02
- Marseille: BOUSS | Le Dôme (Marseille) | 2027-04-09
- Marseille: BIGFLO & OLI | Le Dôme (Marseille) | 2027-11-28
- Marseille: Concert du nouvel an de l’Orchestre Philharmonique de Marseille | Opéra de Marseille (Marseille) | 2026-12-31
- London: The Four Seasons | St George's Hanover Square (London) | 2026-12-23
- London: Smoove | Ministry of Sound (London) | 2026-12-26
- London: Soul Session's Eve Before Eve | Ministry of Sound (London) | 2026-12-27
- London: New Year's Eve | Ministry of Sound (London) | 2026-12-31
- London: DJ Luck & MC Neat's 30 years show | Jazz Cafe (London) | 2026-12-26
- Bergamo: Flaco Biondini, Ellade Bandini e Nik Mazzucconi | DRUSO Ranica (Ranica) | 2026-12-13
- Bergamo: Francesco De Gregori | ChorusLife Arena (Bergamo) | 2027-03-23
- Bergamo: Marco Masini | ChorusLife Arena (Bergamo) | 2027-05-18
- Torino: Matinèe Blah: BLACK VIEW + COLONNELLI | Bar Food Music Cinema (Torino) | 2026-12-13
- Torino: Harakiri | Hiroshima Mon Amour (Torino) | 2026-12-21
- Torino: Verbal Jungle | Hiroshima Mon Amour (Torino) | 2027-01-08
- Torino: Praci | Hiroshima Mon Amour (Torino) | 2027-01-11
- Torino: Dedde | Hiroshima Mon Amour (Torino) | 2027-01-13
- Torino: Cavalli Mongoli | Hiroshima Mon Amour (Torino) | 2027-01-15
- Torino: Alessandro Cognigni | Hiroshima Mon Amour (Torino) | 2027-01-25
- Torino: Candlelight: Queen & ABBA, concerto tributo con pianoforte | Teatro della Concordia (Venaria Reale) | 2026-12-18
- Girona: Nadal a l'Auditori / Familiar | Auditori de Girona (Girona) | 2026-12-29
- Girona: CONCERT DE NADAL 2026 | Catedral de Girona (Girona) | 2026-12-21
- Treviglio: Concerto di Natale “110 e note” | TEATRO NUOVO TREVIGLIO (Treviglio) | 2026-12-17
- Treviglio: Concerto per il Santo Natale | SANTUARIO DELLA MADONNA DELLE LACRIME (Treviglio) | 2026-12-18
- Moncalieri: South Side | Monk Jazz Club (Moncalieri) | 2026-12-18
- Rivoli: ‘C’ERA UNA VOLTA ENNIO MORRICONE’ ALBERTO DI LEONE QUARTET | Hde Martucci (Rivoli) | 2026-12-17
- Rivoli: TETRAD QUARTET | Hde Martucci (Rivoli) | 2026-12-18
- Nichelino: SUNDAY COMPANY – CHRISTMAS GOSPEL SPECIAL | Nidaba Theatre (Nichelino) | 2026-12-18
- Nichelino: Vincent Williams | Nidaba Theatre (Nichelino) | 2026-12-19
- Settimo Torinese: DancerChef | Spazio Combo (Settimo Torinese) | 2026-12-26
- Settimo Torinese: Cesare Mangiocavallo Trio | Casa del Jazz (Settimo Torinese) | 2026-12-13
- Pinerolo: Musiche di Natale con il Corelli | Teatro Sociale (Pinerolo) | 2026-12-17
- Pinerolo: CONCERTO DI CAPODANNO BANDA 4.0 con la Banda Osiris | Teatro Sociale (Pinerolo) | 2026-12-31
- Ivrea: Vocal Christmas, Natale in gospel! | Auditorium Mozart (Ivrea) | 2026-12-18
- Venaria Reale: MADAME – DISINCANTO TOUR | Teatro della Concordia (Venaria Reale) | 2026-12-16
- Madrid: Martin Bruhn | Cafe Berlin - Old Location (Madrid) | 2026-12-26 | review: twin of the hall's own row (Micromambo)
- Madrid: Simuladores | Sala Clamores (Madrid) | 2026-12-26 | review: the hall's own page shows other nights that day
- Madrid: Bresh | Live Las Ventas (Madrid) | 2026-12-26 | review: a party brand, no act named
- Madrid: Piano Jazz | El Café de la Ópera (Madrid) | 2026-12-27 | review: no act named (a nightly house listing)
- Madrid: anti idols | Sala Clamores (Madrid) | 2026-12-30 | review: the hall's own page shows another night that day

## claude-sonnet-5-6

71 calls, 0 failed, 374,616 tokens read, 140,914 written.

Its doubts, by code: date 49, weak_source 37, wrong_town 29, not_music 23, other 16, no_real_hall 14, no_named_night 10, twin 5, other_town 2.

Left-out rows it would publish (79):

- San Francisco: Kim Petras: De-Tour w/Cece Natalie | The Midway (San Francisco) | 2026-12-16
- San Francisco: Baby Snufkin + Bela Ruino + Lunar Mistake | Ivy Room (Albany) | 2026-12-18
- San Francisco: Dirty Rotten Dance Party with Saint Thomas & DJ Dyops | Hopmonk Tavern (Sebastopol) | 2026-12-18
- San Francisco: Cristoph, Almas b2b Pathfynder | Audio (San Francisco) | 2026-12-18
- San Francisco: Sam Feldt | Pure Nightclub (Sunnyvale) | 2026-12-18
- San Francisco: Justice (DJ Set) | Shed A At Pier 48 (San Francisco) | 2026-12-30
- San Francisco: Jamie Xx w/ Honey Dijon, 3kelves b2b Dylan C. Greene | Shed A At Pier 48 (San Francisco) | 2026-12-31
- San Francisco: The Great Gatsby New Years Eve Gala: Savvy, Great | Boho Manor (Monte Rio) | 2026-12-31
- San Francisco: Le Youth, Maj | Hotel Via (San Francisco) | 2026-12-31
- San Francisco: Breakbot & Irfane + Never Dull | The Foundry (San Francisco) | 2026-12-31
- San Francisco: City Nights, Club X, Ritmo Latino | 715 Harrison (San Francisco) | 2026-12-31
- San Francisco: It's A New Day + Breakfast Of Champions 2027 Block Party | The Great Northern (San Francisco) | 2027-01-01
- San Francisco: Four Tet w/ Hagop Tchaparian | Shed A At Pier 48 (San Francisco) | 2027-01-02
- San Francisco: Rufus Du Sol, Dixon b2b Jimi Jules, Julya Karma, Riche | Pier 80 Warehouse (San Francisco) | 2027-01-03
- San Francisco: Hell Heim 3-Year Anniversary: David J, Hypatia, Malice, Nailbunny, Lisa, Pauline, Janessa, Ashley Valentine, Dark Hearts, Vintage, Hearse To Die, Destined Jewel & Chain | California Theatre (Santa Rosa) | 2027-01-08
- San Francisco: Com Truise b2b Matthew Dear | The Independent (San Francisco) | 2027-01-08
- San Francisco: Silvestre Dangond - El Baile de Todos | San Jose Civic (San Jose) | 2026-12-13
- Marseille: Mad Rey B2b Mezigue : All Night Long | Petit Cab (Marseille) | 2026-12-18
- Marseille: Luca Belluco @ Danceteria | Danceteria (Marseille) | 2026-12-31
- Marseille: Charlie Winston + Sorosoro | L'Eden (Marseille) | 2026-12-19
- Marseille: Jérôme Anthony - Moi, Cloclo, Delpech, Dassin, et les Autres… | Le Galet (Marseille) | 2026-12-19
- Marseille: Billx Présent 23h23 Album Tour - Marseille | La Plateforme_ - Entrée Nord (Marseille) | 2026-12-19
- Marseille: K-Pop Forever ! | Le Dôme (Marseille) | 2026-12-28
- Marseille: PH4 Records présente NO ESCAPE NYE THE GRAND FINAL | La Plateforme (Marsella) | 2026-12-31
- Marseille: FEU! CHATTERTON | Le Dôme (Marseille) | 2026-12-18
- Marseille: NINHO ANNONCE LE QUATTRO TOUR | Le Dôme (Marseille) | 2027-02-11
- Marseille: CHRISTOPHE MAÉ | Le Dôme (Marseille) | 2027-04-02
- Marseille: BOUSS | Le Dôme (Marseille) | 2027-04-09
- Marseille: BIGFLO & OLI | Le Dôme (Marseille) | 2027-11-28
- Marseille: Concert du nouvel an de l’Orchestre Philharmonique de Marseille | Opéra de Marseille (Marseille) | 2026-12-31
- London: Smoove | Ministry of Sound (London) | 2026-12-26
- London: KOKO Electronic: Marco Carola (Night 1) | KOKO (London) | 2026-12-26
- London: Kasabian | The O2 Arena (London) | 2026-12-18
- London: Swiftogeddon - The Taylor Themed Club Night - London (Early Show) | Between the Bridges (London) | 2026-12-18
- London: El3ab Yala. arabic & fusion Party | Metropolis - Vauxhall (London) | 2026-12-18
- London: Mozart and Moonlight Sonata by Candlelight | Bloomsbury Central Baptist Church (London) | 2026-12-26
- Bergamo: Flaco Biondini, Ellade Bandini e Nik Mazzucconi | DRUSO Ranica (Ranica) | 2026-12-13
- Bergamo: Philosophical performance | Maite circolo Arci Bergamo (Bergamo) | 2026-12-18
- Bergamo: Francesco De Gregori | ChorusLife Arena (Bergamo) | 2027-03-23
- Bergamo: Marco Masini | ChorusLife Arena (Bergamo) | 2027-05-18
- Bergamo: Dickies Party Night | Star Garden (Bergamo) | 2026-12-25
- Bergamo: Nxtmas Night | Star Garden (Bergamo) | 2026-12-26
- Bergamo: Milonga Christmas Night | Star Garden (Bergamo) | 2026-12-29
- Torino: Harakiri | Hiroshima Mon Amour (Torino) | 2026-12-21
- Torino: Verbal Jungle | Hiroshima Mon Amour (Torino) | 2027-01-08
- Torino: Praci | Hiroshima Mon Amour (Torino) | 2027-01-11
- Torino: Dedde | Hiroshima Mon Amour (Torino) | 2027-01-13
- Torino: Cavalli Mongoli | Hiroshima Mon Amour (Torino) | 2027-01-15
- Torino: Alessandro Cognigni | Hiroshima Mon Amour (Torino) | 2027-01-25
- Torino: Candlelight: colonne sonore del Natale, concerto a lume di candela | Teatro Garybaldi (Settimo Torinese) | 2026-12-18
- Torino: Candlelight: Queen & ABBA, concerto tributo con pianoforte | Teatro della Concordia (Venaria Reale) | 2026-12-18
- Torino: Let's Christmas | Teatro San Giuseppe (Torino) | 2026-12-20
- Girona: Aesthesis i Pilar Talavera | La Marfà (Girona) | 2026-12-17
- Girona: Lax’n’Busto | La Mirona (Salt) | 2026-12-19
- Girona: Nadal a l'Auditori / Participatiu | Auditori de Girona (Girona) | 2026-12-13
- Girona: Nadal a l'Auditori / Familiar | Auditori de Girona (Girona) | 2026-12-29
- Girona: Iván Herzog | Teatre Municipal de Girona (Girona) | 2027-04-03
- Girona: CONCERT DE NADAL 2026 | Catedral de Girona (Girona) | 2026-12-21
- Treviglio: Concerto di Natale “110 e note” | TEATRO NUOVO TREVIGLIO (Treviglio) | 2026-12-17
- Treviglio: Concerto per il Santo Natale | SANTUARIO DELLA MADONNA DELLE LACRIME (Treviglio) | 2026-12-18
- Treviglio: Concerto gospel /natalizio | PORTICO DEL COMUNE (Treviglio) | 2026-12-19
- Alzano Lombardo: Concerto di Natale | Teatro Sociale (Bergamo) | 2026-12-27
- Alzano Lombardo: Magical Mistery Story | Teatro Donizetti (Bergamo) | 2026-12-31
- Settimo Torinese: DancerChef | Spazio Combo (Settimo Torinese) | 2026-12-26
- Settimo Torinese: Anna | Inalpi Arena (Torino) | 2026-12-16
- Pinerolo: Francesco Baccini | Teatro Q77 (Torino) | 2026-12-18
- Pinerolo: Concerto di Natale dell’Orchestra Sinfonica Nazionale della RAI | Auditorium RAI (Torino) | 2026-12-22
- Ivrea: Vocal Christmas, Natale in gospel! | Auditorium Mozart (Ivrea) | 2026-12-18
- Venaria Reale: MADAME – DISINCANTO TOUR | Teatro della Concordia (Venaria Reale) | 2026-12-16
- Madrid: Simuladores | Sala Clamores (Madrid) | 2026-12-26 | review: the hall's own page shows other nights that day
- Madrid: Bresh | Live Las Ventas (Madrid) | 2026-12-26 | review: a party brand, no act named
- Madrid: Piano Jazz | El Café de la Ópera (Madrid) | 2026-12-27 | review: no act named (a nightly house listing)
- Madrid: anti idols | Sala Clamores (Madrid) | 2026-12-30 | review: the hall's own page shows another night that day
- Madrid: Piano Jazz | El Café de la Ópera (Madrid) | 2027-01-10 | review: no act named (a nightly house listing)
- Madrid: Piano Jazz | El Café de la Ópera (Madrid) | 2027-01-14 | review: no act named (a nightly house listing)
- Madrid: Piano Jazz | El Café de la Ópera (Madrid) | 2027-01-17 | review: no act named (a nightly house listing)
- Madrid: Piano Jazz | El Café de la Ópera (Madrid) | 2027-01-21 | review: no act named (a nightly house listing)
- Madrid: Concierto de Blues | La Coquette (Madrid) | 2026-12-23 | review: no act named
- Madrid: Piano Jazz en el Café de la Ópera | El Café de la Ópera (Madrid) | 2026-12-27 | review: twin of row 9 (Piano Jazz)
