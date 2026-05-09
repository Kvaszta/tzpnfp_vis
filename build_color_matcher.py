import re

raw_data = """A, Á
abszintzöld
acélkék
acélszürke
acélzöld
achátszürke
admiráliskék
Adria-kék
áfonyakék
áfonyalila
áfonyavörös
agavezöld
agyagszín
akáclila
akácszín
akromatikus színek (csoport)
akvamarinkék
akváriumkék
alabástromfehér
albínó
alexandriai kék
alizarin
alkálikék
alkannavörös
alkonybíbor
almapiros
almavirágszín
almazöld
almásderes
aloeverazöld
álomfehér
alpakkaszürke
alpesi zöld
alpinfehér
alumíniumszürke
amarantpiros
Amazonas-zöld
ámbraszín
ametisztlila
ananászsárga
angolkék
angolvörös
angolzöld
angyalfehér
angyalszőke
anilinkék
Anna-sárga
antimonsárga
antracitszürke
antwerpeni kék
aranyokker
aranysárga
aranyszínek (csoport)
aranyszőke
árnyékszürke
árvácskalila
arzénnarancs
arzénsárga
arzénzöld
ásványkék
ásványzöld
aszfaltszürke
asztroszürke
atlanti kék
atlaszszürke
avarszín
avignoni sárga
avokadózöld
azbesztszürke
azúr
B
babakék
babarózsaszín
babazöld
babérzöld
babiloni kék
babzöld
bádogszürke
bagariaszín
bagolyszürke
Bahama-beige
bakacsinfekete
bakelitfekete
Balaton-kék
Baltimore-sárga
bambuszzöld
banánsárga
banánzöld
barackrózsaszín
baracksárga
barackvirágszín
bárányfehér
barátszín
Barbie-rózsaszín
baritfehér
baritsárga
barna
barnapiros
barokksárga
bársonybarna
bársonyfekete
bársonykék
bársonyszín
bársonyvörös
bársonyzöld
bauxitvörös
bazaltfekete
bazsalikomzöld
bazsarózsavörös
bécsi fehér
bécsi kék
bécsi sárga
bécsi vörös
bécsi zöld
beige, bézs
beigeszőke
békazöld
Benetton-zöld
bengáli rózsaszín
bengálvörös
bengesárga
benzinzöld
berkenyeszín
berlini kék
Bermuda-kék
berzsenyszín
betonszürke
bíbor
bíborbarna
bíborfekete
bíborkék
bikavadító-vörös
bikavérszín
biliárdzöld
bilikék
birsalmasárga
Bismarck-barna
bisszusz
biszterbarna
bitumenfekete
bivalyfekete
bizánci bíbor
bizánci kék
bodzafehér
bodzafekete
bogáncsfekete
bogáncsviola
bogárfekete
bogárzöld
boglárkasárga
bogyókék
bogyózöld
bolerovörös
bolhaszín
bóluszvörös
bonbonrózsaszín
bonta
borbolyavörös
bordó
borókakék
borókazöld
borostyánsárga
borostyánvörös
borostyánzöld
boroszlánszín
borsárga
borvörös
borsfekete
borsólevesszín
borsózöld
Bounty-kék
boxfekete
bödönkék
bőrbarna
börtönszürke
brandyszín
brémai kék
brémai zöld
brillantrózsaszín
brit kék
brokátvörös
brokkolizöld
bronzbarna
bronzvörös
bronzzöld
brüsszeli sárga
bugyirózsaszín
bujazöld
burgundi vörös
burnótbarna
buszkék
búvárkék
búzabarna
búzasárga
búzaszőke
búzavirágkék
buzérvörös
büdöskőszín
bükkfaszín
bürökzöld
C, CS
calvados-szín
cápabőrszürke
cápakék
cappuccinobarna
caput mortuum
Cassius-bíbor
Cayenne-vörös
cédruszöld
céklavörös
cementszürke
cementzöld
chamois
chartres-i kék
chartreuse-szín
Chianti-vörös
chilivörös
cigánybarna
cigányfekete
cigánypiros
cigányzöld
ciklámenszín
cimetszín
cinkfehér
cinksárga
cinkzöld
cinóber
cinóberzöld
cipruszöld
cirmos
cirmosszürke
citromsárga
citromzöld
citrusszínek (csoport)
Coca-Cola-piros
cordobai bíbor
Coventry-kék
cölinkék
cukorfehér
cukorkarózsaszín
cukorkaszínek (csoport)
cukormázrózsaszín
curacaokék
currysárga
cyan, ciánkék
csalánzöld
császárbíbor
császárkék
császársárga
császárvörös
császárzöld
csauszín
csecsemőkék
csecsemőrózsaszín
csehzöld
cserebogárszín
cserépvörös
cseresznyefaszín
cseresznyepiros
cseresznyevirágszín
cserszín
cserzett
csibesárga
csigavérszín
csikóbarna
csillámzöld
csipkebogyószín
csipkefehér
csipkerózsaszín
csízzöld
csókaszín
csokoládébarna
csontfekete
csontszín
Csontváry-kék
csukaszürke
D
dáliasárga
daliveres, delivörös
damaszkuszi kék
darázsszín
daruszürke
datolyabarna
delfinszürke
delfti kék
denimkék
deres
dérfehér
dinnyepiros
dinnyesárga
dinnyezöld
dióbarna
diófaszín
diópácszín
diózöld
diplomatakék
diszkósárga
dohánybarna
dohányzöld
dolomitszürke
döglégyzöld
drapp
drinápolyi vörös
Dubarry-rózsaszín
dzsungelzöld
E, É
ébenfekete
ecetvirágszín
égerfekete
égerszín
egérszürke
égetett okker
égetett sziena
égetett umbra
égkék
égővörös
egreszöld
egyiptomi barna
egyiptomi kék
egyiptomi narancs
éjfekete
éjkék
ekrü, écru
elefántcsontfehér
elefántcsontfekete
elefántszürke
ellentétes színpárok
encián
enyvszín
eozinzöld
eperszín
eperszőke
epezöld
érckék
ércsárga
érczöld
erdőzöld
erikaviola
estbíbor
etruszkvörös
EU-kék
ezüstfehér
ezüstősz
ezüstszínek (csoport)
ezüstszürke
F
fácánbarna
fagyalkék
faggyúsárga
fagylaltszínek (csoport)
fahéjszín
fajanszkék
fakó
falfehér
fánkszín
farkasszürke
farmerkék
fátyolszín
fazekaszöld
fazékkék
fecskefekete
fecskekék
fedőfehér
fegyverszürke
fehér
fekete
felhőfehér
felhőszürke
fémszínek (csoport)
fémszürke
fenyőszín
fenyőzöld
Ferrari-piros
flamandfehér
flamingórózsaszín
flanelszürke
fogolyszín
fókabarna
foszforszínek (csoport)
fosszín
földbarna
földszínek (csoport)
földszürke
földzöld
fövenysárga
fövenyszőke
franciakék
franciazöld
frankfurti fekete
fréz
ftalo-kék
ftalo-zöld
fuksziaszín
fügebarna
füstbarna
füstkék
füstszín
fűszerzöld
fűzöld
G, GY
gagátfekete
galagonyapiros
galambfehér
galambkék
galambősz
galambszürke
galambvérszín
gálickék
garnélarákvörös
gázkék
gekkózöld
gémszürke
genovai kék
gennysárga
gesztenyebarna
gesztenyepürészín
gilisztaszín
gipszfehér
gleccserfehér
gleccserkék
gólyafehér
gólyahírsárga
gombaszín
görényszín
görögbíbor
görögfehér
görögkék
görögzöld
gőzszín
grafitszürke
gránátalmavirág-szín
gránátalmavörös
gránátvörös
gránitszürke
gránitvörös
grapefruitsárga
grispánszín
grünspán
Gucci-zöld
Guignet-zöld
gumifekete
gumiguttisárga
gyantasárga
gyapjúfehér
gyapotfehér
gyászfekete
gyékényszín
gyémántfehér
gyémántzöld
gyertyafehér
gyíkzöld
gyolcsfehér
gyökérkrapp
gyömbérszín
gyöngyfehér
gyöngyrózsaszín
gyöngysárga
gyöngyszínek (csoport)
gyöngyszürke
gyöngyzöld
gyöngyvirágfehér
H
habánkék
habfehér
Habsburg-sárga
hagymahéjszín
hagymalila
hagymazöld
hajnalbíbor
hajnalkék
hajnalpiros
hajnalszőke
hajszín
halálfekete
halottfehér
hamuszürke
hamvas színek (csoport)
hamvasszőke
han-bíbor
han-kék
hanzasárga
hányászöld
haragoszöld
harangvirágkék
harmatszín
hárszöld
hattyúfehér
havannabarna
hegyikék
hegyizöld
hematitszürke
hematitvörös
hennavörös
herculaneumi kék
hermelinfehér
hernyózöld
hideg színek (csoport)
hidrogénszőke
higanyszürke
Himalája-fehér
hínárzöld
hirtelenszőke
hófehér
hóka
holdezüst
holdkőkék
hollandkék
hollandrózsaszín
hollófekete
holtfehér
hólyagzöld
homárvörös
homokbarna
homoksárga
homokszín
homokszőke
Hooker-zöld
horizontkék
hölgyfehér
húgysárga
hullafehér
hullámkék
hupikék
húslevesszín
húsrózsás
hússzín
hypofehér
I, Í
ibolyaszín
indiai sárga
indiai vörös
indigó
indigólila
íriszkék
íriszzöld
irizáló színek (csoport)
iromba
írvörös
írzöld
iszapszürke
Izabellaszín
J
jácintkék
jácintpiros
jadezöld
Jaguár-zöld
jajvörös
japánpiros
japánsárga
jázminfehér
jégfehér
jégkék
jégzöld
jelzősárga
jelzővörös
jelzőzöld
jobbágykék
jódbarna
juharfaszín
juharszirupszín
jujubapiros
K
kacsasárga
kadmiumnarancs
kadmiumsárga
kadmiumvörös
kadmiumzöld
kagylóezüst
kagylófehér
kagylókék
kagylórózsaszín
kagylószín
kakabarna
kakadukék
kakaóbarna
kakaspiros
kákazöld
kaktuszzöld
kaláris
kalászsárga
kaméleonzöld
kanárisárga
kankalinsárga
kanonoklila
kányafekete
kapornyaszín
káposztazöld
Kapri-kék
kaprizöld
karamellszín
kardinálpiros
karibi kék
karmazsin
kármin
karottaszín
karvalybarna
kasmírkék
kasmírvörös
kasseli barna
kasseli sárga
kaszárnyasárga
katángkék
katonaszín
kátrányfekete
kávébarna
kék
kekiszürke
keleti kék
keltazöld
kenderfehér
kendermagos
kenderszín
kenderszőke
kénsárga
kenyérbarna
kerámiakék
kéregbarna
kese
khaki, keki
kígyósárga
kígyózöld
kikericssárga
kínai fehér
kínai kék
kínai vörös
kínai zöld
királybíbor
királyfekete
királykék
királysárga
királyvörös
kísértetfehér
kislibasárga
kivizöld
klinkervörös
klórfehér
klorofillzöld
kobaltkék
kobaltsárga
kobaltviola
kobaltzöld
kóc-szín
kócsagfehér
kókuszfehér
kólabarna
kolbászzsír-metál
kolerasárga
kolibrizöld
komplementer  színek (csoport)
konyakszín
koporsófekete
korallkék
korallpiros
korallrózsaszín
korallzöld
kórházfehér
kórházzöld
koromfekete
kosenilvörös
kovaszürke
ködlila
ködszürke
kökényszín
kökörcsinkék
kökörcsinsárga
kölni fekete
köpenykék
kőrisbogárzöld
kőrissárga
kőrisszín
kőrisvörös
körömvirágsárga
körtesárga
kőszínek (csoport)
kőszürke
krapp
krémsárga
krémszín
krémszőke
krémzöld
kremsi fehér
kreol
krétafehér
krimson-lakk
kristályfehér
kristályfekete
kristálykék
krizantémfehér
krizokollazöld
krokodilzöld
krókuszsárga
krómnarancs
króm-oxid-zöld
króm-oxid-zöld  tüzes
krómsárga
krómszín
krómvörös
krómzöld
krumplibarna
kukásautó-narancs
kukoricasárga
kukoricazöld
kunkék
kurkumasárga
kvarcszürke
L
láboskék
lagúnakék
lakk színek (csoport)
lámpakorom-fekete
lángszín
lángvörös
lárvafehér
lávavörös
lavórkék
lazacszín
lázpiros
leánderszín
legyesszürke
Leithner-kék
lencsezöld
lenkék
lensárga
lenszőke
lepkekék
levegőkék
levélzöld
levendulakék
levendulalila
lézerkék
libafoszöld
libazöld
lignitbarna
lila
liliomfehér
liliomzöld
limezöld
limonádézöld
lincolni zöld
lisztfehér
litoponfehér
lódenzöld
lombzöld
löszsárga
lüszter színek (csoport)
M
mackóbarna
macskazöld
magaszínű
magenta
magnóliafehér
magyalpiros
magyarzöld
mahagóni
majakék
májbarna
májsárga
májvörös
majolikakék
majolikasárga
májuszöld
makadámdiószín
mákkék
mákosszürke
mákvirágszín
malachitzöld
malacrózsaszín
Malaga-vörös
maláriasárga
málnaszín
malterszürke
mályva
mandarinsárga
mandarinzselészín
mandulabarna
mandulavirágszín
mandulazöld
mangánbarna
mangánfekete
mangánkék
mangánviola
mangósárga
Manhattan-szürke
marcipánfehér
margarétafehér
márgaszín
márgavörös
Mária-Terézia-sárga
Mária-kék
Marokkó-narancs
marrone
mars viola
marsala
márványfehér
márványvörös
matrózkék
matt színek (csoport)
Mazarin-kék
mazsolabarna
Medici-színek
mediterrán színek (csoport)
medvebarna
medvecukor-fekete
meggyvörös
méhsárga
melaszbarna
meleg színek (csoport)
mentazöld
menyétbarna
méregzöld
Merida-zöld
mészfehér
mészkék
metálszínek (csoport)
mézeskalácsbarna
mézszín
mézszőke
mézgasárga
mezőzöld
Mikulás-piros
Milka-lila
Milori-kék
mimózasárga
míniumvörös
misztikkék
Mitis-zöld
mocsárszín
mogyoróbarna
mogyorószőke
mohamedánkék
mohaszürke
mohazöld
mojitozöld
mokkafekete
mókusbarna
mókusszürke
molnárkék
Monarchia-sárga
mongolsárga
mozdonyfekete
mozdonyszőke
múmiabarna
muranoi vörös
murokszín
muskátbarna
muskátlipiros
muskátlirózsaszín
muskotályszín
mustársárga
mustszín
muszlinkék
műanyagszínek (csoport)
műtőszöld
N, NY
nádszín
nádzöld
Nanking-sárga
naplementeszín
napnarancs
napsárga
napraforgósárga
Napoleon-kék
nápolyi sárga
narancs
narancssárga
narancsvörös
nárciszsárga
naspolyaszín
natúrszínek (csoport)
nedvzöld
nefelejcskék
nefritzöld
négerbarna
nektárszín
nemzeti színek (csoport)
neonszínek (csoport)
nepáli sárga
nikkelszürke
nikkel-titánsárga
Nilus-kék
Nílus-zöld
növényi fekete
nude
nugátbarna
nyalókaszínek (csoport)
nyárfehér
nyárkék
nyárpiros
nyárszínek (csoport)
nyárzöld
nyersfehér
nyersszín
nyírfaszín
nyúlszürke
O, Ö
óarany
obszidiánfekete
okker
olajbarna
olajfazöld
olajfekete
olajkék
olajsárga
olajszürke
olajzöld
olív, olíva
ólomfehér
ólom-ónsárga
ólompír
ólomszürke
ombré
ónfehér
ónszürke
ónixfekete
opálfehér
opálkék
opálzöld
orchideafehér
orchidealila
ordas
organzalila
orgonalila
orientvörös
orosz kék
oroszzöld
oroszlánrőt
orpimentsárga
ostyafehér
osztráksárga
osztrigaszürke
Oxford-kék
Oxford-zöld
oxid-fekete
oxid-sárga
oxid-vörös
ökörvérvörös
ördögfekete
ördögvörös
örménykék
örményvörös
ősz
őszarany
őszfehér
őszi színek (csoport)
őszibarackszín
őszilombszín
őzbarna
P
pacsulirózsaszín
padlizsánlila
páfrányzöld
palackzöld
palafekete
palakék
palaszürke
palazöld
paliszanderbarna
pálmazöld
palomino
papagájszínek (csoport)
papagájzöld
papírfehér
pápista szín
paprikapiros
paradicsompiros
paradicsomszőke
parafaszín
parasztezüst
paraszti szürke
parasztrózsaszín
parasztzöld
parázsvörös
párducfekete
párizsi kék
párizsi zöld
pármai lila
pasztellszínek (csoport)
patinazöld
patkányszürke
patyolatfehér
pávakék
pávaszínek (csoport)
pávazöld
Payne-szürke
pázsitzöld
pecsenyevörös
pecsétvörös
pej
pekánszín
pelenkarózsaszín
pelikánrózsaszín
penészzöld
pergamenszín
Perkin-lila
permanenszöld
permetkék
pernyeszürke
perui sárga
perzsakék
perzsanarancs
perzsasárga
perzsavörös
perzsazöld
petrolkék
pezsgőszín
pézsmabarna
pink
pipacspiros
pirók
piros
pisisárga
piskótasárga
piszkosszőke
pisztáciazöld
pisztrángszürke
pitypangsárga
platinaszőke
platinaszürke
pocsolyaszín
pokolfekete
pokolvörös
polárkék
Polestar-kék
Pompadour-  rózsaszín
Pompeji-kék
Pompeji-sárga
Pompeji-vörös
pontyszürke
ponyvazöld
porcelánfehér
porcelánkék
porcelánrózsaszín
porfírvörös
poroszkék
porszürke
postazöld
posztóborskék
Pozzuoli-vörös
prériszürke
provence-i kék
publikánszín
púderkék
púderrózsaszín
púderszínek (csoport)
pulykavörös
puncsszín
püspöklila
R
rácfekete
rágógumi-rózsaszín
rákvörös
récezöld
rekettyesárga
reklámszínek (csoport)
répasárga
répavörös
repcesárga
retekvörös
rézbőrű
rézkék
rézrozsdazöld
rézsárga
rézvörös
rézzöld
rezedasárga
rezedazöld
rhodamine-vörös
ribancvörös
ribizlipiros
rigófekete
rigósárga
ringlólila
riolitvörös
rizsfehér
rizsporszín
rókasárga
rókavörös
római bíbor
római okker
római vörös
rozészín
rozmaringzöld
rózsabarna
rózsabogárzöld
rózsafaszín
rózsapiros
rózsaszín
rozsdavörös
rőt
Rubens-vörös
rubinfekete
rubinvörös
S
sáfránypiros
sáfránysárga
sajtsárga
salakvörös
salátazöld
salétromsárga
samottszín
Sangria-vörös
sápadt
sáraranyszín
sárfehér
sárfekete
sárga
sárig, sár-
sárkányvérvörös
sárkányvörös
sarkifényvörös
sáskazöld
sászöld
satinober,  szatinóber
savószín
Scheele-zöld
Schiaparelli-  rózsaszín
schweinfurti zöld
sellakvörös
selyemcukor-  rózsaszín
selyemcukorzöld
selyemszín
selyemzöld
semleges színek (csoport)
sepia, szépia
seszínű
sherryszín
Shrek-zöld
siitakeszín
sinopia, szinópia
sirályszürke
sivatagsárga
sivatagszürke
skandinávkék
skandinávszőke
skarabeuszzöld
skarlát
skótzöld
smalt
smaragdzöld
sófehér
Solferino-bíbor
sompiros
sonkavörös
sóskazöld
sörszín
sötét- ld. Árnyalat
spanyolbarna
spanyolfehér
spanyolfekete
spanyolvörös
spanyolzöld
spárgazöld
spenótzöld
spinellvörös
spongyasárga
strandkorlátkék
sütőtökszín
svédszőke
svédvörös
svédzöld
SZ
szafarisárga
Szahara-sárga
szalmasárga
szalmaszőke
szaloncukor-  rózsaszín
szamárszürke
szamócapiros
szantálvörös
szarkalábkék
szarkaszínű
szarszínű
szaruszín
szaruszürke
szarvasbarna
szászkék
szaténokker
szaténrózsaszín
szaturnuszfehér
szaturnuszvörös
szattyánszín
szederjes
szederkék
szedervörös
szegfűbarna
szegfűvörös
szeladon
szénasárga
szénfekete
Szent János-fehér
szépiabarna
szerecsen
sziena
szilfabarna
szilvafekete
szilvakék
szirénakék
sziromfehér
szirupszín
szivárványszínek (csoport)
szolibarna
szög-
szőke
szőkeszemű
szőlőfekete
szőlőpiros
szőlőszín
szurfűszín
szurokfekete
szürke
szűzfehér
T
tábori barna
tábori szürke
tajtékfehér
takonyzöld
taplószín
tarjagos
tarka (csoport)
Tarlós-kék
tavaszi rózsaszín
tavaszi sárga
tavaszi színek (csoport)
tavaszkék
tavaszzöld
taxisárga
teakbarna
teaporszín
tearózsaszín
teaszín
technozöld
téglarózsaszín
téglavörös
tehénlila
tejeskávészín
tejfehér
tejkék
tejfelfehér
tejfelszőke
tekhelet-kék
Telemagenta
télfehér
téli színek (csoport)
templomsárga
tengerészkék
tengerkék
tengerzöld
terepszín
terrakotta
testszín
tésztafehér
teveszín
Thénard-kék
tintafekete
tintakék
tiroli zöld
titánfehér
Tizian-kék
Tizian-vörös
tób
tojáshéjszín
tojássárga
tollfehér
topázkék
topázsárga
topázzöld
tornádóvörös
tortarózsaszín
toszkánvörös
toszkánzöld
Tóth Menyhért-fehér
tózöld
tökfőzelékszín
töksárga
tölgyszín
törökkék
törökvörös
törökzöld
Trabant-kék
trópusi színek (csoport)
tujazöld
tulipánpiros
tulipiros
tundrazöld
turmalinzöld
Turnbull-kék
túrófehér
tusfekete
tücsökfekete
tüdőszín
tündérfehér
türkiz
türkizzöld
tüzes krómoxidzöld
tűzliliomszín
tűzoltópiros
tűzvörös
tyrosi/türoszi bíbor
U, Ü
uborkazöld
újpiros, újveres
ultramarin
umbra
uránsárga
uszodakék
UV színek (csoport)
üszökfekete
üvegzöld
V, W
vadászzöld
vaddisznószín
vadfekete
vadgalambkék
vadrózsa-szín
vadszilvaszín
vadszín
vadszőlőpiros
vagonvörös
vájlingkék
vajszín
vakfehér
vakfekete
vakisa
vakolatszürke
vakondszürke
Valentino-vörös
Van Dyck-barna
Van Eyck-zöld
Van Gogh-sárga
vaniliasárga
varangyzöld
varjúfekete
vas-cián-kék
vasfekete
vasporszürke
vasvörös
vászonfehér
vattacukor-rózsaszín
vattafehér
velencei fehér
velencei skarlát
velencei vörös
venyigefekete
verbénaszín
vérbíbor
vérfehér
vérvörös
vércsevörös
vérnarancsszín
verdigris
verébszürke
vermilion
veronai zöld
Veronese-zöld
veronikaszín
viagrakék
viaszfehér
vidrabarna
viharkék
világos- ld. Árnyalat
villámfehér
villamossárga
viola
viridián
vízkék
vízszínű
vízzöld
vörhenyes
vörös
vörösáfonyaszín
vörösbegytojás-kék
vörösokker
vörösrézszín
vulkánvörös
Wartburg-kék
wasabizöld
wenge
Windows-kék
Winsor-kék
Winsor-zöld
Y
Yves Klein-kék
Z, ZS
zafírkék
zománckék
zombizöld
zöld
zöldalmaszín
zöldikeszín
zuzmózöld
zsályaszín
zsemleszín
zsengezöld
zsetfekete
zsírfehér
zsufa
"""

cleaned_colors = set()

# Process line by line
for line in raw_data.split('\n'):
    line = line.strip()
    if not line:
        continue
    # skip letters A, Á, B, C, CS etc
    if re.match(r'^[A-ZÁÉÍÓÖŐÚÜŰ, ]+$', line):
        continue
    # skip groups
    if '(csoport)' in line:
        continue
    if 'ld. Árnyalat' in line:
        continue
    # cleanup double spaces
    line = re.sub(r'\s+', ' ', line)
    
    # split by comma (like "beige, bézs" or "khaki, keki")
    for part in line.split(','):
        part = part.strip()
        if not part:
            continue
        
        # Also clean up trailing hyphens if any
        if part.endswith('-'):
            part = part[:-1].strip()
        
        cleaned_colors.add(part.lower())

# Let's add standard modifiers that could be prepended to ANY basic color
# "világos", "sötét", "neon", "fluo", "matt", "fényes", "pasztell"
# But we can handle this in the regex logic in the python file we generate.
# Let's generate a python file.

# Additional practical colors for construction/workwear
extra_colors = ['antracit', 'króm', 'inox', 'terep', 'transparent', 'átlátszó', 'víztiszta', 'szálcsiszolt', 'mattkróm', 'elefántcsont', 'karamell']
for ec in extra_colors:
    cleaned_colors.add(ec.lower())

sorted_colors = sorted(list(cleaned_colors), key=lambda x: (-len(x), x))

code = '''import re

# Ezt a fájlt automatikusan generáltuk egy hatalmas magyar színlistából.
# A lista hossza szerint csökkenő sorrendben van rendezve, 
# hogy a hosszabb kifejezések ("sötétkék") hamarabb matcheljenek, mint a rövidebbek ("kék").

COLORS = [
'''
for c in sorted_colors:
    code += f'    "{c}",\n'
code += ''']

# Gyakori módosítók (prefixek), amelyeket a színek elé írhatnak
MODIFIERS = [
    "világos", "sötét", "neon", "fluo", "matt", "fényes", "pasztell", "mély", "élénk"
]

def _build_regex():
    # Készítünk egy regexet, ami:
    # 1. Opcionálisan elfogad egy módosítót kötőjellel vagy szóközzel
    # 2. Megkeresi az egyik ismert színt
    # 3. Opcionálisan megenged egy második színt kötőjellel vagy perjellel (pl. szürke-kék)
    
    modifiers_str = "|".join(re.escape(m) for m in MODIFIERS)
    colors_str = "|".join(re.escape(c) for c in COLORS)
    
    # Alap szín minta (opcionális módosítóval)
    single_color_pattern = rf'(?:(?:{modifiers_str})[\s\-]*)?(?:{colors_str})'
    
    # Elválasztó a dupla színekhez (pl. / vagy + vagy kötőjel, opcionális szóközökkel)
    separator = r'\s*(?:[\-\/\+]|\s+és\s+)\s*'
    
    # Teljes minta: egy szín, amit esetleg követhet elválasztó és egy másik szín (akárhányszor)
    pattern = rf'(?i)(?<![a-záéíóöőúüűA-ZÁÉÍÓÖŐÚÜŰ])({single_color_pattern}(?:{separator}{single_color_pattern})*)(?![a-záéíóöőúüűA-ZÁÉÍÓÖŐÚÜŰ])'
    
    return re.compile(pattern)

COLOR_REGEX = _build_regex()

def extract_color(text: str) -> str | None:
    """
    Kikeresi a megadott szövegből az első felismert színt.
    Kettős színeket is felismer, rendezi és egyedi elemeket ad vissza (pl. fekete/fehér).
    """
    if not text:
        return None
        
    match = COLOR_REGEX.search(text)
    if match:
        raw_color = match.group(1).lower().strip()
        # Split by any separator
        parts = re.split(r'\s*(?:[\-\/\+]|\s+és\s+)\s*', raw_color)
        # Keep unique, sort to ensure "fekete/fehér" == "fehér/fekete"
        unique_parts = sorted(list(set(p for p in parts if p)))
        return "/".join(unique_parts)
    
    return None

if __name__ == "__main__":
    # Test
    test_phrases = [
        "Delta Plus cipő ASTI S1P szürke-kék 43",
        "Delta Plus cipő COMO S1P kék 41",
        "Delta Plus MiamiS1P terep cipő 36",
        "Delta Plus DARWIN3 kabát Tengerészkék M",
        "Valami nagyon Sötét-króm színű dolog",
        "FLUO narancs pulóver",
        "Semmi szín nincs itt"
    ]
    for p in test_phrases:
        print(f"{p} -> {extract_color(p)}")
'''

with open("color_matcher.py", "w", encoding="utf-8") as f:
    f.write(code)

print(f"Generated color_matcher.py with {len(sorted_colors)} colors.")
