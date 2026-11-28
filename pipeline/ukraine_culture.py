"""Regional culture for the Ukraine edition (web/data/ua/culture.json): dishes, crafts, music, rites and festivals.

The owner's rule, in order:

1. Official lists first. Every element of the Ministry of Culture's National List of Intangible Cultural Heritage
   (CC BY 4.0), cited by its protection number, and UNESCO's 7 Ukrainian elements (cited as UNESCO's; UNESCO's open
   dataset is CC BY-SA 4.0, so only its titles, years and addresses are read, never its text).
2. Elements the List gives to the whole country (borscht, pysanka, holubtsi, the Generous Evening, Christmas Eve and
   two country-wide safeguarding practices) are shown once, "across Ukraine", never per region.
3. Only where a region has fewer than 2 official entries, 2 or 3 picks "selected by this project", each with a citation.
4. Crimean Tatar elements are Crimea's (the List also names the places where displaced families keep them).

Every one-line text is this project's own, from the facts of the cited source (the List's name, place and domain).
The List is a PDF with no machine-readable copy: the table below was read from it by hand (home regions checked one
by one), and the build stops if the downloaded PDF is not the one the table was read from.
"""

from __future__ import annotations

import hashlib
import json

LIST_FILE = "ich_national_list.pdf"
LIST_URL = ("https://mincult.gov.ua/wp-content/uploads/2026/10/"
            "nacz%E3%80%93onalnyy%E3%80%93-perelik-elementiv-nks_compressed.pdf")
LIST_PAGE = ("https://mincult.gov.ua/kulturna-spadshchyna/"
             "natsionalnyy-perelik-elementiv-nematerialnoi-kulturnoi-spadshchyny-ukrainy/")
# The consolidated List as of the order of 25 September 2026, the copy the table below was read from.
LIST_SHA256 = "98a5cc5614a50311cdb4079d7f093ff56ac87125b798c97d22f96b56a3cb7721"
UNESCO_FILE = "unesco_ich_ua.json"
UNESCO_URL = ("https://data.unesco.org/api/explore/v2.1/catalog/datasets/ich001/records?"
              "select=ich_public_ref,inscription_year,title_en,type_acronym,countries,http_url_en"
              "&where=countries%3D%22UA%22&order_by=ich_public_ref&limit=100")

NATIONAL = "UA"  # the home of an element the List gives to the whole country
KOBZAR = ("VOL", "DNI", "ZAP", "KYO", "LVI", "RIV", "KHE", "KHA", "POL", "CHK")  # 053 kobzarstvo, as listed
LEMKO = ("TER", "ZAK", "LVI", "IVF", "LUH", "MYK")  # 118, 119: where the List places the Lemko community
HUTSUL = ("ZAK", "IVF", "CHV")

# protection number -> UNESCO public reference (ich.unesco.org), for the 7 elements on UNESCO's lists
UNESCO = {"004": "893", "005": "1194", "001": "1456", "009": "1601", "022": "1852", "046": "2134", "053": "2136"}

# (protection number, home regions, kind, name, one line in this project's words, the List's own name)
ELEMENTS = [
    ("001", ("IVF",), "craft", "Kosiv painted ceramics",
     "Painted earthenware of the town of Kosiv, on UNESCO's Representative List since 2019.",
     "Традиція Косівської мальованої кераміки"),
    ("002", ("SUM",), "craft", "Krolevets pattern weaving",
     "Pattern weaving of the town of Krolevets, for clothing and home textiles.",
     "Кролевецьке переборне ткацтво"),
    ("003", ("POL",), "craft", "Opishnia ceramics", "Pottery made in Opishne, in the Poltava region.",
     "Опішнянська кераміка"),
    ("004", ("DNI",), "craft", "Petrykivka painting",
     "Ornamental folk painting of Petrykivka, on UNESCO's Representative List since 2013.",
     "Петриківський розпис – українське декоративно-орнаментальне малярство ХІХ – ХХІ ст."),
    ("005", ("DNI",), "music", "Cossack songs of Dnipropetrovsk Oblast",
     "Cossack songs sung across the oblast, on UNESCO's urgent safeguarding list since 2016.",
     "Козацькі пісні Дніпропетровщини"),
    ("006", ("KYO",), "music", "Songs of Luka village", "The singing tradition of the village of Luka, in the Kyiv region.",
     "Пісенна традиція села Лука Києво-Святошинського району Київської області"),
    ("007", ("POL",), "craft", "Reshetylivka white-on-white embroidery",
     "Embroidery in white thread on white cloth, as done in Reshetylivka.",
     "Технологія виконання вишивки «білим по білому» селища Решетилівка Решетилівського району Полтавської області"),
    ("008", ("POL",), "craft", "Reshetylivka carpets", "Carpets woven with plant ornaments in Reshetylivka.",
     "Традиції рослинного килимарства селища Решетилівка Решетилівського району Полтавської області"),
    ("009", ("CRI",), "craft", "Ornek, the Crimean Tatar ornament",
     "Crimean Tatar ornament and the knowledge behind it, also kept by displaced craft families; on UNESCO's "
     "Representative List since 2021.",
     "Орьнек – кримськотатарський орнамент та знання про нього"),
    ("010", ("VIN",), "craft", "Bubnivka painted pottery", "Ornamental painting of the pottery of Bubnivka village.",
     "Традиція орнаментального розпису бубнівської кераміки"),
    ("011", ("ZHY", "RIV"), "craft", "Tree beekeeping", "Keeping bees in hives hollowed in trees, in Polissia's forests.",
     "Бортництво"),
    ("012", HUTSUL, "craft", "Hutsul pysanka", "Easter eggs decorated in Hutsul patterns, in Kosmach, Verkhovyna and "
     "other Carpathian villages.", "Традиція гуцульської писанки"),
    ("013", ("ZAP",), "dish", "Et ayaklak, the Karaite meat pie", "The meat pie baked by the Karaites of Melitopol.",
     "Традиція приготування ет аяклак (караїмський пиріжок з м’ясом). Досвід караїмів Мелітополя"),
    ("014", ("RIV",), "rite", "Leading the Kust", "The 'Kust' (bush) rite of the Polissian village of Svarytsevychi.",
     "Традиція обряду «Водіння Куста» у селі Сварицевичі Дубровицького району Рівненської області"),
    ("015", ("KHM",), "craft", "Samchyky painting", "Decorative painting from the villages of Samchyky and Sakhnivtsi.",
     "Традиція декоративного розпису села Самчики"),
    ("016", ("CHN",), "craft", "Oleshnia pottery", "Pottery of Oleshnia and Zamhlai, listed as needing urgent care.",
     "Олешнянське гончарство Чернігівщини"),
    ("017", ("CHN",), "craft", "Chernihiv woodcarving", "Artistic woodcarving across Chernihiv Oblast.",
     "Художнє дереворізьблення Чернігівщини"),
    ("018", ("IVF",), "music", "Hutsul carols and plesy", "Hutsul Christmas carolling and its plesy, in Kryvorivnia "
     "and the other villages of Verkhovyna raion.",
     "Гуцульська коляда та плєси Верховинського району Івано-Франківської області"),
    ("019", ("IVF",), "music", "Arkan with Kovalivka", "The Arkan dance, danced with the Kovalivka, in the villages "
     "around Pechenizhyn.", "Звичай виконувати танець Аркан з Ковалівкою в Печеніжинській ОТГ"),
    ("020", ("KHA",), "craft", "Valky clay whistle", "Clay toy whistles made in Valky, Koviahy and nearby villages.",
     "Мистецтво виготовлення звукової глиняної забавки «Валківський свищик»"),
    ("021", ("VIN",), "craft", "Wax wreaths of Vinnytsia", "Ritual 'wax' wreaths made in Vinnytsia, Tulchyn and Chahiv.",
     "Технологія виготовлення «воскових» вінків на Вінниччині"),
    ("022", (NATIONAL,), "dish", "Ukrainian borscht",
     "Cooking borscht, kept in every region; on UNESCO's urgent safeguarding list since 2022.",
     "Культура приготування українського борщу"),
    ("023", HUTSUL, "craft", "Carpathian lizhnyk", "Weaving lizhnyky, thick woollen blankets, in the Carpathian villages.",
     "Карпатське ліжникарство"),
    ("024", ("TER",), "craft", "Borshchiv embroidery", "Folk embroidery of Borshchiv and its villages by the Dniester.",
     "Борщівська народна вишивка"),
    ("025", ("VIN",), "craft", "Klembivka shirt", "Embroidered shirts 'with a flower' from the village of Klembivka.",
     "Технологія створення клембівської сорочки «з квіткою»"),
    ("026", ("VIN",), "festival", "Leading the Volodar", "An Easter round of games and songs in Roskoshivka village.",
     "Великоднє гуляння «Водити Володара» в селі Розкошівка Теплицького району Вінницької області"),
    ("027", ("LVI",), "dish", "Yavoriv pie", "The pie baked in the town of Yavoriv by its own recipe.",
     "Традиція приготування яворівського пирога"),
    ("028", ("LVI",), "craft", "Matskovychi Christmas star",
     "A round, three-dimensional Christmas star, made as in the village of Matskovychi.",
     "Створення об’ємної сферичної різдвяної звізди села Мацьковичі"),
    ("029", ("KHA",), "dish", "Sakhnovshchyna korovai", "The ritual korovai bread of the Sakhnovshchyna villages.",
     "Знання і практики приготування сахновщинського короваю"),
    ("030", ("KHA",), "craft", "Kharkiv kotsy weaving", "Keeping alive the weaving of kotsy rugs in Kharkiv, Valky "
     "and Koviahy: a listed good practice.", "Традиційне харківське коцарство"),
    ("031", ("CHV",), "festival", "Bukovynian Malanka", "New Year Malanka processions in the villages of Bukovyna.",
     "Новорічна традиція буковинського маланкування"),
    ("032", ("ODE",), "music", "Klezmer of Kodyma", "Klezmer music as played in Kodyma and its villages.",
     "Особливості виконання клезмерської музики Подільського (Кодимського) району Одеської області"),
    ("033", ("ODE",), "rite", "Moshu carolling", "Men's Christmas carolling, the Moshu rite of Orlivka village.",
     "Різдвяний обряд «Мошу» (обряд чоловічої коляди)"),
    ("034", ("ODE",), "dish", "Biliaivka fish yushka", "Fish soup cooked and shared in the town of Biliaivka.",
     "Знання, вміння та практики, що стосуються приготування та споживання біляївської рибної юшки"),
    ("035", ("ODE",), "craft", "Folk art museum of Odesa region",
     "A folk art museum used as a living space where the region's traditions are taught: a listed good practice.",
     "Музей традиційного народного мистецтва як інтерактивний простір нематеріальної культурної спадщини Одещини"),
    ("036", ("ODE",), "dish", "Milina", "Milina and the skills and customs of making it, in Zoria, Delzhyler, Kulevcha "
     "and other southern villages.", "Міліна – знання, навички та звичаї"),
    ("037", ("ODE",), "craft", "Dry-stone building", "Building with stone laid dry, without mortar, in Zahnitkiv and "
     "nearby villages.", "Метод будівництва «суха кладка»"),
    ("038", ("CHK",), "dish", "Buzynnyk", "A sweet dish of elderberries, cooked in Pleshkani, Kovrai and Helmiaziv.",
     "Бузинник – десертна страва з бузини, традиції приготування та споживання"),
    ("039", ("ZHY",), "dish", "Krupky of Mostove", "Krupky, the ritual dish of the village of Mostove.",
     "Традиція приготування обрядової страви «крупки» с. Мостове Андрушівської громади Житомирської області"),
    ("040", ("LVI",), "craft", "Yavoriv wooden toys", "Wooden toys made in Ivano-Frankove and the Yavoriv area.",
     "Мистецтво виготовлення яворівської дерев’яної забавки"),
    ("041", ("DON",), "dish", "Avdiivka kasha", "Porridge cooked for feasts and for remembrance in Avdiivka.",
     "Звичай і технологія приготування святкової та поминальної каші у місті Авдіївка Донецької області"),
    ("042", ("ZAK",), "craft", "Iza wickerwork", "Weaving baskets and furniture from willow in the village of Iza.",
     "Традиція лозоплетіння в с. Іза Хустського району"),
    ("043", ("IVF",), "festival", "Koliada na Maizliakh", "An international Christmas carol festival in "
     "Ivano-Frankivsk: a listed good practice.", "Міжнародний Різдвяний фестиваль «Коляда на Майзлях»"),
    ("044", HUTSUL, "dish", "Hutsul bryndza", "Sheep's cheese of the Hutsul mountains, from Rakhiv raion and its "
     "neighbours.", "Гуцульська бриндзя"),
    ("045", ("ODE",), "dish", "Platsynda", "Platsynda, a filled flatbread, in the villages of the Frumushyka valley.",
     "Культура приготування та споживання плацинди у селах долини річки Фрумушика"),
    ("046", (NATIONAL,), "craft", "Pysanka",
     "Decorating Easter eggs, a tradition of every region; on UNESCO's Representative List since 2024.",
     "Українська писанка: традиція і мистецтво"),
    ("047", ("KYO",), "craft", "Tree beekeeping of Kyiv Oblast", "Honey from hives hollowed in trees, in Shpyli and "
     "Rudnia-Shpylivska.", "Бортництво Київської області"),
    ("048", ("VOL",), "craft", "Turiisk straw weaving", "Weaving with straw in Turiisk and its villages.",
     "Традиція соломоплетіння у Турійській громаді Волинської області"),
    ("049", ("CRI",), "dish", "Chiberek and yantyk", "Two Crimean Tatar pastries and the customs of cooking them.",
     "Практика та культурний контекст приготування «чіберек» та «янтик» -традиційних страв кримських татар"),
    ("050", ("ZAK",), "dish", "Plum lekvar", "Thick plum jam cooked in Bene, Hecha, Botar and other villages.",
     "Сливовий леквар – традиція приготування та культура споживання на Закарпатті"),
    ("051", ("TER",), "rite", "Sowing with a horse", "New Year greetings 'sowing' with a horse in the village of Vistria.",
     "Обряд «засівання з конем у селі Вістря Чортківського району Тернопільської області»"),
    ("052", ("VIN",), "dish", "Ritual breads of Vinnytsia", "Breads baked for feasts and rites across Vinnytsia Oblast.",
     "Традиційний обрядовий хліб Вінниччини"),
    ("053", KOBZAR, "music", "Kobzarstvo", "Songs of the kobzars on the kobza and lira; UNESCO lists their "
     "safeguarding programme as a good practice (2024).", "Кобзарство"),
    ("054", ("SUM",), "dish", "Wedding ducks of Richky", "Bread 'ducks' baked for weddings in the village of Richky.",
     "Випікання весільних утят у селі Річки"),
    ("055", ("LUH",), "dish", "Zelekivka zlyvanka", "Zlyvanka, the ritual dish of the village of Zelekivka.",
     "Обряд приготування страви «Зелеківська зливанка»"),
    ("056", ("LVI",), "rite", "Nadsiannia dialect", "The Nadsiannia speech of Stariava, Zaverkhy, Mystychi and Tsykiv.",
     "Надсянська говірка на теренах Мостищини"),
    ("057", ("IVF", "CHV"), "craft", "Hutsul cooperage", "Hutsul wooden vessels and barrels, from Vyzhnytsia and the "
     "Kosiv villages.", "Гуцульська боднарка"),
    ("058", ("LVI",), "craft", "Hlyniany patterned textiles", "Patterned woven cloth of Hlyniany and nearby villages.",
     "Мистецтво виготовлення глинянського візерункового текстилю"),
    ("059", ("CHV",), "craft", "Taistra bags", "Woven shoulder bags of Bukovyna and Bessarabia, and how they are worn.",
     "Буковинська та бессарабська тайстра: традиції виготовлення та побутування"),
    ("060", ("SUM",), "music", "Horiuny culture museum", "A village museum in Nova Sloboda that keeps the songs and "
     "customs of the Horiuny: a listed good practice.",
     "Практика з охорони горюнської культури «Музеєм горюнської культури» в селі Нова Слобода Конотопського району "
     "Сумської області"),
    ("061", ("RIV",), "music", "Polissian dudka-vykrutka", "Making and playing a Polissian folk pipe, in the north of "
     "Dubrovytsia and Rokytne.", "Поліська дудка-викрутка: традиції виготовлення та гри"),
    ("062", ("ODE",), "dish", "St George's breads of Krynychne", "Ritual breads baked for St George's Day in Krynychne.",
     "Традиція приготування та споживання обрядових хлібів до Дня Святого Георгія села Криничне"),
    ("063", ("KYO",), "craft", "Obukhovychi weaving", "Weaving in the village of Obukhovychi, listed as needing urgent "
     "care.", "Обуховицьке ткацтво"),
    ("064", ("VIN",), "craft", "Cattail weaving", "Weaving from cattail in Shchitky and Pysarivka.",
     "Традиції рогозоплетіння"),
    ("065", ("RIV",), "rite", "Dressing grave crosses", "Dressing the crosses on graves in the villages of Rivne "
     "Polissia.", "Традиція наряджання могильних хрестів на Рівненському Поліссі"),
    ("066", (NATIONAL,), "dish", "Holubtsi", "Cabbage rolls, cooked in every region with local fillings.",
     "Приготування української традиційної страви «Голубці»"),
    ("067", ("ODE",), "craft", "Bessarabian sheep farming", "Traditional sheep farming of southern Bessarabia and "
     "the knowledge that goes with it.", "Культура традиційного вівчарства Бессарабії та знання, пов'язані з ним"),
    ("068", ("IVF",), "rite", "Greeting the Vasyls", "New Year greetings to men named Vasyl, in Lypivka and nearby "
     "villages.", "Традиція повіншування Василів у селі Липівка Рогатинської територіальної громади "
     "Івано-Франківської області"),
    ("069", ("CHV",), "rite", "Bukovynian memorial tree", "A small tree hung with gifts, made for memorial rites in "
     "Bukovyna's villages.", "Буковинське поминальне деревце з дарами"),
    ("070", ("LUH",), "craft", "Beekeeping of Svatove", "Traditional beekeeping in the villages around Svatove, listed "
     "as needing urgent care.", "Традиційне ремесло бджільництва у Сватівському районі Луганської області"),
    ("071", HUTSUL, "craft", "Hutsul woodcarving", "Hutsul carving in wood, from Kosiv, Kuty and the mountain villages.",
     "Традиція гуцульського художнього дереворізьблення"),
    ("072", ("IVF",), "rite", "Malanka of Belelui", "The New Year Malanka rite of the village of Belelui.",
     "Традиційний обряд Маланка с. Белелуя Івано-Франківської області"),
    ("073", ("IVF",), "craft", "Prykarpattia beadwork", "Women's beaded jewellery of Kosmach, Verkhovyna and other "
     "Prykarpattia villages.", "Традиційні жіночі прикраси із бісеру на Прикарпатті"),
    ("074", ("POL",), "craft", "Hadiach embroidery", "Embroidering women's shirts in the Hadiach area.",
     "Традиція і технологія вишивки жіночої сорочки на Гадяччині"),
    ("075", ("CHV",), "craft", "Wreath with feather grass", "A festive Bukovynian wreath set with feather grass, from "
     "Ridkivtsi, Mahala and Toporivtsi.", "Буковинський урочистий вінок з ковилою"),
    ("076", ("DNI",), "dish", "Zlyvana kasha", "A ritual porridge cooked in Karnaukhivka.",
     "Обряд приготування зливаної каші"),
    ("077", ("SUM",), "dish", "Varena of Boromlia", "Varena, a ritual drink brewed in the village of Boromlia.",
     "Технологія приготування обрядового напою «Варена» в селі Боромля"),
    ("078", ("DON", "LUH"), "rite", "Chasing the vipers", "A rite of driving away vipers, kept in Iskra and in the "
     "Nyzhnia Duvanka hromada.", "Обряд «Гоніння гадюк»"),
    ("079", (NATIONAL,), "craft", "Safeguarding crafts and folk art", "A country-wide practice of keeping traditional "
     "crafts and folk art alive.", "Практика з охорони традиційних ремесел та народного мистецтва"),
    ("080", ("LUH",), "rite", "Braiding the wedding braid", "Braiding the bride's hair, a wedding rite of "
     "Bilokurakyne.", "Обряд заплітання весільної коси в селищі Білокуракине"),
    ("081", ("KYO",), "craft", "Obukhiv embroidered towel", "Embroidered rushnyky (towels) of Obukhiv and the villages "
     "around it.", "Традиція і технологія виготовлення Обухівського «шитого» рушника"),
    ("082", ("DON",), "dish", "Lenten holubtsi with potato", "Lenten cabbage rolls filled with potato, as cooked in "
     "Soniachne.", "Пісні голубці з картоплею, традиція приготування та споживання"),
    ("083", HUTSUL, "festival", "Mira", "The traditional Mira feast, held in parts of Zakarpattia, Ivano-Frankivsk and "
     "Chernivtsi oblasts.", "Традиційне свято «Міра»"),
    ("084", ("VOL",), "craft", "Kamin-Kashyrskyi weaving", "Traditional weaving in the villages around "
     "Kamin-Kashyrskyi.", "Традиційне ткацтво у Камінь-Каширській громаді"),
    ("085", (NATIONAL,), "music", "Generous Evening", "The Generous Evening and its shchedrivky songs, kept everywhere "
     "with local variations.", "Традиція Щедрого вечора в Україні"),
    ("086", ("SUM",), "dish", "Okhtyrka dried fruit", "Sushka, fruit dried in the villages of the Okhtyrka area.",
     "Традиція приготування сушки з фруктів у селах Охтирщини"),
    ("087", ("LUH",), "rite", "Herbal lore of Starobilsk", "Knowing and gathering healing herbs, in the Starobilsk "
     "hromada.", "Традиція травництва Старобільського краю"),
    ("088", ("CHV",), "craft", "Kobolchyn ceramics", "Pottery of the village of Kobolchyn, listed as needing urgent "
     "care.", "Коболчинська кераміка"),
    ("089", ("VIN",), "dish", "Zozuli porridge", "Zozuli porridge, cooked in Dashkivtsi, Zarvantsi and other villages.",
     "Традиції приготування та споживання каші «Зозулі»"),
    ("090", ("DON",), "dish", "Zatirka of Kryva Luka", "Zatirka, a dish of rubbed dough, as the village of Kryva Luka "
     "makes it.", "Традиція приготування затірки у селі Крива Лука"),
    ("091", ("CRI",), "dish", "Crimean Tatar coffee", "Making and serving coffee the Crimean Tatar way, with its "
     "customs.", "Кавова традиція кримських татар"),
    ("092", ("CRI",), "music", "Agyr ava and Kaitarma", "A traditional Crimean Tatar dance, kept wherever Crimean "
     "Tatars live in Ukraine.", "Агир ава ве Кайтарма -традиційний танець кримських татар"),
    ("093", (NATIONAL,), "craft", "Safeguarding Hutsul patterns", "A programme of the Junior Academy of Sciences that "
     "teaches Hutsul ornament across the country.",
     "Практика з охорони «Гуцульських узорів (орнаменту) та пов’язаного з ним культурного простору»"),
    ("094", ("ODE",), "rite", "Ashyk game", "Ashyk, a folk game of the Bulgarian and Gagauz villages of the south.",
     "Традиційна народна гра «Ашик»"),
    ("095", ("IVF",), "music", "Serben dance", "Serben, a ritual men's dance of the village of Chortovets.",
     "Традиція виконання ритуального чоловічого танцю «Сербен» у селі Чортовець"),
    ("096", ("IVF",), "dish", "Hutsul cheese figures", "Figures shaped from cheese in the Hutsul villages of Kosiv and "
     "Verkhovyna.", "Культура традиційної гуцульської сирної пластики"),
    ("097", ("VOL",), "rite", "Reading the Crown", "'Reading the Crown', a wedding rite of Volyn villages.",
     "Весільний обряд «Читання корони»"),
    ("098", ("LVI",), "music", "Lviv bell-ringing", "Ringing church bells, a part of every feast in Lviv.",
     "Традиція дзвонарства у Львові"),
    ("099", ("LVI",), "dish", "Zasypana kapusta", "A cabbage dish of the Stryi, Zhydachiv and Khodoriv area.",
     "Культура приготування та споживання «Засипаної капусти»"),
    ("100", ("ZAK", "LVI"), "craft", "Boiko pin pysanka", "Boiko Easter eggs decorated with a pin, from Turka and its "
     "villages.", "Традиція створення бойківської писанки булавкою"),
    ("101", ("KYO",), "rite", "Setting up the Vikha", "Setting up the Vikha pole, a custom of the Pereiaslav area.",
     "Обряд встановлення «Віхи» на Переяславщині"),
    ("102", ("KYV",), "craft", "Thatching at Pyrohiv", "Roofing houses with straw and reed, taught at the National "
     "Museum of Folk Architecture: a listed good practice.",
     "Програма з охорони традиції покриття хат соломою та очеретом у Національному музеї народної архітектури та "
     "побуту України"),
    ("103", ("LVI",), "craft", "Horodok stitch", "The Horodok embroidery stitch, revived in Horodok, Uhry, Bratkovychi "
     "and Cherliany.", "Техніка вишивки «Городоцький шов» («городоцький стіб»)"),
    ("104", ("LVI",), "craft", "Sokal shirt", "The embroidered shirt of Sokal, along the Western Bug.",
     "Традиції, знання та уміння, пов’язані із сокальською сорочкою"),
    ("105", (NATIONAL,), "rite", "Christmas Eve and Christmas", "The Holy Evening and Christmas, kept in every region "
     "with its own customs.", "Традиції Святого вечора та Різдва в Україні"),
    ("106", (NATIONAL,), "rite", "Holy Evening supper", "Marking the Holy Evening in Ukraine and among Ukrainians "
     "abroad.", "Традиція відзначення Святого вечора в Україні"),
    ("107", ("CHV",), "rite", "Holy Evening in Bukovyna", "Christmas Eve as kept in every town and village of "
     "Chernivtsi Oblast.", "Традиція Святого вечора на Буковині"),
    ("108", ("CHV",), "rite", "Summer on the polonyny", "Taking cattle to summer pastures on the polonyny of Bukovyna "
     "and the stigny of Bessarabia.",
     "Традиція випасання худоби на буковинських полонинах та бессарабських стигнах Чернівецької області"),
    ("109", ("DON",), "dish", "Psatyr", "Psatyr, the ritual bread of the Greeks of the Azov coast, and its customs.",
     "Культурні звичаї та способи самовираження, пов’язані з обрядовим хлібом Надазовських греків (Псатир)"),
    ("110", ("KYV",), "music", "St Michael's bell-ringing", "Bell-ringing at St Michael's Golden-Domed Monastery, from "
     "the alarm to the victory peal.",
     "Традиція дзвонарства Свято-Михайлівського Золотоверхого монастиря: від набату до тридзвону перемоги"),
    ("111", ("MYK",), "rite", "Divuvannia", "Divuvannia, a rite kept in the town of Bashtanka.",
     "Обряд «Дівування» у м. Баштанка Миколаївської області"),
    ("112", HUTSUL, "craft", "Hutsul brasswork", "Brass ornaments and metalwork of the Hutsul region.",
     "Мосяжні традиції Гуцульщини"),
    ("113", ("LVI",), "rite", "Braiding the fate", "A wedding rite of 'braiding the fate', in the villages of Stryi "
     "raion.", "Весільний обряд заплітання долі"),
    ("114", ("POL", "SUM", "KHA"), "dish", "Slobozhanshchyna Christmas gingerbread", "Baking ritual gingerbread for "
     "Christmas and giving it away, in Kotelva, Hrun and nearby.",
     "Традиція випікання та дарування обрядових різдвяних пряників на Слобожанщині"),
    ("115", ("LUH",), "festival", "Trinity feast of Shulhynka", "The church feast of the village of Shulhynka, held at "
     "Trinity.", "Традиції храмового свята на Трійцю у селі Шульгинка Луганської області"),
    ("116", ("MYK",), "craft", "Tavriia painting", "Decorative painting of rooms and objects, around Mykolaiv, Ochakiv "
     "and Voznesensk.",
     "Традиція і практика просторового та ужиткового оздоблення на Миколаївщині: таврійський розпис"),
    ("117", ("SUM",), "rite", "Tales of the Konotop witch", "Stories of the Konotop witch, still told in Konotop and "
     "Pidlypne.", "Культура побутування бувальщин про конотопську відьму"),
    ("118", LEMKO, "dish", "Lemko kyselytsia", "Kyselytsia, a sour soup of the Lemkos, cooked where the community "
     "settled.", "Традиція приготування та споживання киселиці в лемківській спільноті"),
    ("119", LEMKO, "craft", "Kryvulka", "The kryvulka, a Lemko woman's beaded collar, and how it is made.",
     "Кривулька – лемківська жіноча нагрудна прикраса: орнаментальні традиції та технологія виготовлення"),
    ("120", ("CHV",), "dish", "Bukovynian Easter breads", "Easter breads of Bukovyna, the paska and babka of its "
     "towns and villages.", "Культура і традиції, пов'язані з Великодніми обрядовими хлібами на Буковині"),
    ("121", ("CHK",), "dish", "Shpachky of Horodyshche", "Shpachky, small bird-shaped buns, baked in Horodyshche and "
     "its villages.", "Традиція приготування «шпачків» на Городищині"),
    ("122", ("TER",), "rite", "Dressing the Way of the Cross", "Dressing the crosses of the Way of the Cross in the "
     "village of Monastyrok.", "Традиція вбирання хрестів Хресної дороги у селі Монастирок Тернопільської області"),
    ("123", ("LVI",), "craft", "Sokal ceramics", "Pottery of Sheptytskyi and Sosnivka, and how it is used.",
     "Традиція побутування та мистецтво створення сокальської кераміки"),
    ("124", ("KIR",), "dish", "Koniky i baryshni cookies", "Christmas cookies in the shape of horses and young ladies, "
     "made and given in Holovkivka.",
     "Традиція виготовлення та дарування обрядового різдвяного печива «коники і баришні»"),
    ("125", ("IVF",), "craft", "Feather wedding wreath", "A wedding wreath of feathers, made in Velykyi Kliuchiv.",
     "Мистецтво виготовлення весільного пір’яного вінка у селі Великий Ключів Івано-Франківської області"),
    ("126", ("ZAP",), "music", "Zaporozhian tulumbasy", "Making and playing tulumbasy, the Zaporozhian kettle drums.",
     "Традиція виготовлення та гри на Запорозьких тулумбасах"),
    ("127", ("RIV",), "craft", "Serpanok weaving", "Weaving serpanok, a fine sheer cloth, around Dubrovytsia.",
     "Традиція серпанкового ткацтва"),
    ("128", ("DON",), "rite", "Miners' tales of the guardian spirit", "Miners' stories of a spirit that guards the "
     "coal mines of the Donbas.", "Шахтарські бувальщини про духа-охоронця"),
    ("129", ("DON", "ODE", "MYK", "LVI", "ZAP", "DNI"), "festival", "Panair", "Panair, the feast of Ukraine's Greeks, "
     "with food and folk games.", "Панаїр – традиція святкування греків України"),
]

# Picks for the four regions with fewer than two official entries. Each cites the page its facts are from; the text
# is this project's own. docs/UKRAINE.md lists them for the owner's review.
SELECTED = {
    "KHE": [
        ("watermelon-festival", "festival", "Watermelon festival, Hola Prystan",
         "A watermelon festival held in Hola Prystan since 2003, with weighing of the biggest fruit.",
         "https://uk.wikipedia.org/wiki/Фестиваль_«Український_кавун_—_солодке_диво»",
         "Українська Вікіпедія: Фестиваль «Український кавун — солодке диво»"),
        ("tavria-games", "festival", "Tavria Games, Kakhovka",
         "A multi-genre festival of music and shows, held in Kakhovka from 1992 to 2008.",
         "https://uk.wikipedia.org/wiki/Таврійські_ігри", "Українська Вікіпедія: Таврійські ігри"),
    ],
    "SEV": [
        ("khersones-games", "festival", "Khersones Games",
         "A theatre festival of the Black Sea countries in Sevastopol, a state festival of Ukraine from 1994.",
         "https://zn.ua/ART/teatralnyy_gorod_sevastopol.html", "Дзеркало тижня, 14 July 1995: Театральный город Севастополь"),
        ("art-wine-fest", "festival", "Art Wine Fest, Chersonesus",
         "An international wine festival held in the Chersonesus reserve in August 2012.",
         "https://www.unian.ua/economics/agro/652575-u-sevastopoli-proyde-mijnarodniy-festival-vinnogo-mistetstva-art-wine-fest.html",
         "УНІАН, 22 May 2012: У Севастополі пройде міжнародний фестиваль винного мистецтва Art Wine Fest"),
    ],
    "KHM": [
        ("medzhybizh-pilgrimage", "rite", "Hasidic pilgrimage, Medzhybizh",
         "Hasidim from many countries come to the grave of the Baal Shem Tov each year on 6 Sivan, since the late 1980s.",
         "https://uk.wikipedia.org/wiki/Єврейська_громада_Меджибожа", "Українська Вікіпедія: Єврейська громада Меджибожа"),
        ("kamianets-balloons", "festival", "Balloon festivals, Kamianets-Podilskyi",
         "Hot-air balloons fly over the fortress at two festivals a year, in May and in October.",
         "https://www.ukrainer.net/en/kamianets-balloons/", "Ukrainer: Kamianets-Podilskyi. Balloons over the Fortress"),
    ],
    "KIR": [
        ("theatre-of-coryphaei", "music", "Theatre of Coryphaei",
         "Marko Kropyvnytskyi's troupe, founded in Yelysavethrad (now Kropyvnytskyi) in 1882, joined drama with song.",
         "https://en.wikipedia.org/wiki/Theatre_of_Coryphaei", "English Wikipedia: Theatre of Coryphaei"),
        ("veresnevi-samotsvity", "festival", "Veresnevi samotsvity",
         "A September theatre festival in the Coryphaei's city, held for the 30th time in 2000.",
         "https://zn.ua/ART/teatralnaya_mekka_ukrainy.html", "Дзеркало тижня, 6 October 2000: Театральная Мекка Украины"),
    ],
}

RULE = ("Each region shows its elements of the Ministry of Culture's National List of Intangible Cultural Heritage "
        "and UNESCO's lists. Where a region has fewer than two, this project adds a few picks, each with its source.")
VINTAGE = "National List: the Ministry's order of 25 September 2026. UNESCO's lists: retrieved {retrieved}."


def register_inputs(source):
    source("mcip_ich_list", "National List of Intangible Cultural Heritage Elements of Ukraine",
           "Ministry of Culture of Ukraine", LIST_PAGE, "CC BY 4.0", "Consolidated list, order of 25 September 2026",
           ["Culture of each region (dishes, crafts, music, rites, festivals)"],
           "The 129 elements of the National List, each cited by its protection number, with the region the list "
           "places it in. Elements the list gives to the whole country are shown once, as across Ukraine; Crimean "
           "Tatar elements are Crimea's.", {LIST_FILE: LIST_URL})
    source("unesco_ich", "Intangible Cultural Heritage elements of Ukraine", "UNESCO", "https://ich.unesco.org/en/state/ukraine-UA",
           "CC BY-SA 4.0", "Retrieved {retrieved}", ["Culture entries on UNESCO's lists"],
           "Ukraine's seven elements on UNESCO's lists, with the year each was inscribed. Only titles, years and "
           "addresses are used; every line on the map is this project's own.", {UNESCO_FILE: UNESCO_URL})
    source("culture_picks", "Regional culture selected by this project", "Wikipedia contributors, Dzerkalo Tyzhnia, "
           "UNIAN and Ukrainer, as each entry cites", "https://uk.wikipedia.org/",
           "Facts cited from each page, text written by this project",
           "2026", ["Culture of Kherson, Sevastopol, Khmelnytskyi and Kirovohrad"],
           "Two picks for each region with fewer than two official elements, marked as selected by this project. "
           "Each links the page its facts come from; no text is copied.", {})


def unesco_elements(source_dir):
    """{protection number: (title, year, url)} from UNESCO's open dataset, checked against the table."""
    rows = json.loads((source_dir / UNESCO_FILE).read_text(encoding="utf-8"))["results"]
    by_ref = {r["ich_public_ref"]: r for r in rows}
    if set(by_ref) != set(UNESCO.values()):
        raise ValueError(f"UNESCO lists other elements for Ukraine than the table: {sorted(by_ref)}")
    return {no: (by_ref[ref]["title_en"], by_ref[ref]["inscription_year"], by_ref[ref]["http_url_en"])
            for no, ref in UNESCO.items()}


def entry(no, kind, name, text, title, unesco):
    if no in unesco:
        u_title, _, url = unesco[no]
        return {"id": f"ich-{no}", "name": name, "kind": kind, "text": text, "status": "unesco",
                "ref": {"list_no": no, "url": url, "title": u_title}}
    return {"id": f"ich-{no}", "name": name, "kind": kind, "text": text, "status": "national_list",
            "ref": {"list_no": no, "url": LIST_URL, "title": title}}


def culture_doc(source_dir, abbrs):
    sha = hashlib.sha256((source_dir / LIST_FILE).read_bytes()).hexdigest()
    if sha != LIST_SHA256:
        raise ValueError(f"The National List PDF changed ({sha}): re-read it and update ELEMENTS and LIST_SHA256")
    unesco = unesco_elements(source_dir)
    if [e[0] for e in ELEMENTS] != [f"{n:03d}" for n in range(1, 130)]:
        raise ValueError("ELEMENTS must hold the List's 129 protection numbers in order")
    regions = {a: [] for a in abbrs}
    national = []
    for no, homes, kind, name, text, title in ELEMENTS:
        e = entry(no, kind, name, text, title, unesco)
        for home in homes:
            (national if home == NATIONAL else regions[home]).append(e)
    for abbr, picks in SELECTED.items():
        if len(regions[abbr]) >= 2:
            raise ValueError(f"{abbr} has {len(regions[abbr])} official entries: no picks may be added")
        regions[abbr] += [{"id": f"pick-{pid}", "name": name, "kind": kind, "text": text, "status": "selected",
                           "ref": {"url": url, "title": title}} for pid, kind, name, text, url, title in picks]
    thin = [a for a, entries in regions.items() if len(entries) < 2]
    if thin:
        raise ValueError(f"regions with fewer than two culture entries: {thin}")
    return {"rule": RULE, "sources": ["mcip_ich_list", "unesco_ich", "culture_picks"], "national": national,
            "regions": regions}


def write_culture(write, source_dir, abbrs):
    from .ukraine_layers import retrieved

    doc = culture_doc(source_dir, abbrs)
    write("culture", {"version": 1, "vintage": VINTAGE.format(retrieved=retrieved(source_dir, UNESCO_FILE)), **doc})
    picks = sum(e["status"] == "selected" for es in doc["regions"].values() for e in es)
    print(f"    culture: {len(ELEMENTS)} National List elements ({len(doc['national'])} across Ukraine), "
          f"{picks} picks selected by this project")
