import type { LocaleCode } from '../../lib/i18n';

type Pair = [title: string, text: string];

export type SiteCopy = {
  sector: string;
  pages: [Pair, Pair, Pair];
  facts: [string, string, string];
  steps: [Pair, Pair, Pair];
  offers: [Pair, Pair];
  questions: [Pair, Pair];
  note: Pair;
  tip: Pair;
};
export type SiteId = 'sora' | 'loopline' | 'bruma';

export const siteCopy: Record<LocaleCode, Record<SiteId, SiteCopy>> = {
  en: {
    sora: {
      sector: 'Ceramics workshop',
      pages: [
        [
          'Clay by the river',
          'At Sora we throw small batches of stoneware in a former boathouse. The next wheel is yours.',
        ],
        [
          'Make your first bowl',
          'Learn to centre a ball of clay, lift the walls and shape a rim. Clay and firing are included.',
        ],
        [
          'Visit the workshop',
          'Follow the quay to the blue gate. Our doors are open Wednesday to Saturday, 10 am to 6 pm.',
        ],
      ],
      facts: ['Pottery wheels', 'Places per class', 'House glazes'],
      steps: [
        ['Centre', 'Steady the clay with both hands.'],
        ['Shape', 'Pull up the walls and trim the foot.'],
        ['Glaze', 'Pick a finish and leave the firing to us.'],
      ],
      offers: [
        ['First bowl', 'Two hours at the wheel and one fired bowl.'],
        ['Weekend set', 'Two mornings to make a matching cup and plate.'],
      ],
      questions: [
        [
          'When can I collect my piece?',
          'We send a message after the second firing, usually in three weeks.',
        ],
        ['Do I need tools?', 'We provide tools and aprons. Wear closed shoes.'],
      ],
      note: [
        'From our potter',
        'Before shaping the handle, we ask you to hold the cup with both hands.',
      ],
      tip: [
        'Collection shelf',
        'Bring the number stamped on your class card. We wrap each piece in recycled paper.',
      ],
    },
    loopline: {
      sector: 'Digital product studio',
      pages: [
        [
          'A clearer first minute',
          'Loopline helps software teams spot where new users hesitate and test a better first session.',
        ],
        [
          'Choose a sprint',
          'Bring a working demo and one question. We deliver a tested prototype with notes for engineers.',
        ],
        [
          'Design handoff',
          'Your team leaves with editable files, a decision log and an ordered list of follow-up tests.',
        ],
      ],
      facts: ['Working days', 'User interviews', 'Tested flows'],
      steps: [
        ['Map', 'Trace the path from sign-up to the first useful action.'],
        ['Build', 'Make two clickable versions of the hardest step.'],
        ['Test', 'Watch new users try both versions and record what gets in their way.'],
      ],
      offers: [
        ['Flow review', 'An annotated walkthrough and three fixes to prioritise.'],
        ['Design sprint', 'Five days of prototyping, interviews and handoff.'],
      ],
      questions: [
        ['Who owns the files?', 'We transfer the source files to your workspace on the final day.'],
        [
          'Can our engineers join?',
          'Invite them to the first mapping session and the final review.',
        ],
      ],
      note: [
        'Design lead',
        'Our first question is what someone can do before they need to read a guide.',
      ],
      tip: [
        'After launch',
        'Two weeks after release we meet for 30 minutes to review activation data together.',
      ],
    },
    bruma: {
      sector: 'Woodland cabins',
      pages: [
        [
          'Wake beside the lake',
          'Two timber cabins sit among the pines at Bruma. A path through the reeds leads to a quiet swim.',
        ],
        [
          'Choose your cabin',
          'Each nightly rate includes linen, breakfast and a basket of firewood.',
        ],
        [
          'Getting here',
          'Leave the main road at the stone bridge. The last stretch is a gravel lane through the forest.',
        ],
      ],
      facts: ['Cabins', 'Minutes to the lake', 'Hectares of woodland'],
      steps: [
        ['Park', 'Leave your car by the green barn.'],
        ['Collect the key', 'Use the code in your arrival message at the wooden gate.'],
        ['Walk', 'Follow the numbered lanterns to your cabin.'],
      ],
      offers: [
        ['Shore cabin', 'A double bed and a small deck facing the water.'],
        ['Pine cabin', 'Two bedrooms and a covered terrace for four.'],
      ],
      questions: [
        ['When is check-in?', 'Arrive from 3 pm and leave by 11 am.'],
        ['Can we bring a dog?', 'One dog is welcome in Pine cabin with advance notice.'],
      ],
      note: ['Your hosts', 'We leave breakfast at the door at eight so you can eat on the deck.'],
      tip: [
        'Late arrivals',
        'The path lights switch off at ten. A torch hangs inside the key box.',
      ],
    },
  },
  ru: {
    sora: {
      sector: 'Гончарная мастерская',
      pages: [
        [
          'Глина у реки',
          'В бывшей лодочной станции Sora мы делаем небольшие серии керамической посуды. За соседним кругом ждём вас.',
        ],
        [
          'Ваша первая пиала',
          'Научитесь центрировать глину, вытягивать стенки и оформлять край. Глина и обжиг входят в стоимость.',
        ],
        [
          'В гостях у мастеров',
          'Идите по набережной до синих ворот. Мы открыты со среды по субботу с 10 до 18 часов.',
        ],
      ],
      facts: ['Гончарных кругов', 'Мест в группе', 'Авторских глазурей'],
      steps: [
        ['Центруем', 'Удерживайте глину обеими руками по центру круга.'],
        ['Формуем', 'Вытяните стенки и подрежьте основание.'],
        ['Глазуруем', 'Выберите покрытие, а обжиг мы возьмём на себя.'],
      ],
      offers: [
        ['Первая пиала', 'Два часа за кругом и одна готовая пиала.'],
        ['Набор за выходные', 'За два утра слепите чашку с подходящим блюдцем.'],
      ],
      questions: [
        ['Когда забирать работу?', 'Напишем после второго обжига, обычно через три недели.'],
        ['Нужны свои инструменты?', 'Инструменты и фартуки выдадим. Приходите в закрытой обуви.'],
      ],
      note: [
        'Слово гончара',
        'Прежде чем лепить ручку, мы просим вас подержать чашку в обеих ладонях.',
      ],
      tip: [
        'Полка готовых работ',
        'Назовите номер с карточки занятия. Каждую работу завернём в переработанную бумагу.',
      ],
    },
    loopline: {
      sector: 'Дизайн цифровых продуктов',
      pages: [
        [
          'Первая минута в приложении',
          'Loopline помогает командам разобраться, где останавливаются новые пользователи, и проверить более понятный путь.',
        ],
        [
          'Выберите формат работы',
          'Принесите рабочую версию продукта и один вопрос. На выходе получите проверенный прототип с пояснениями для разработки.',
        ],
        [
          'Передача в разработку',
          'Вашей команде останутся исходники, журнал решений и список следующих проверок в порядке приоритета.',
        ],
      ],
      facts: ['Рабочих дней', 'Интервью', 'Проверенных сценария'],
      steps: [
        ['Разбираем путь', 'Проследим путь от регистрации до первого полезного действия.'],
        ['Собираем прототип', 'Сделаем два интерактивных варианта сложного шага.'],
        [
          'Проверяем',
          'Дадим новым пользователям попробовать оба варианта и запишем, где они запутались.',
        ],
      ],
      offers: [
        ['Разбор сценария', 'Комментарии к каждому шагу и три первоочередных исправления.'],
        ['Дизайн-спринт', 'Пять дней на прототип, интервью и передачу в разработку.'],
      ],
      questions: [
        [
          'У кого останутся файлы?',
          'В последний день перенесём исходники в ваше рабочее пространство.',
        ],
        ['Можно пригласить разработчиков?', 'Пригласите их на первый разбор и итоговую встречу.'],
      ],
      note: [
        'Руководитель дизайна',
        'Первым делом спрашиваем, что человек успеет сделать до того, как ему понадобится инструкция.',
      ],
      tip: [
        'После запуска',
        'Через две недели после выпуска встретимся на полчаса, чтобы вместе посмотреть на число активированных аккаунтов.',
      ],
    },
    bruma: {
      sector: 'Лесные домики',
      pages: [
        [
          'Проснуться у озера',
          'Два деревянных домика Bruma стоят среди сосен. К тихому месту для купания ведёт тропинка через камыши.',
        ],
        ['Выберите домик', 'В стоимость ночи входят бельё, завтрак и корзина дров.'],
        [
          'Как добраться',
          'Сверните с шоссе у каменного моста. Последний отрезок пути пройдёт по гравийной дороге через лес.',
        ],
      ],
      facts: ['Домика', 'Минут до озера', 'Гектаров леса'],
      steps: [
        ['Парковка', 'Оставьте машину у зелёного амбара.'],
        ['Ключ', 'Введите код из письма у деревянной калитки.'],
        ['Тропинка', 'Идите к домику по фонарям с его номером.'],
      ],
      offers: [
        ['Берег', 'Двуспальная кровать и терраса у воды.'],
        ['Сосна', 'Две спальни и крытая терраса на четверых.'],
      ],
      questions: [
        ['Во сколько заезд?', 'Ждём вас с 15 часов. Выезд до 11 утра.'],
        ['Можно с собакой?', 'В «Сосну» можно взять одну собаку. Предупредите нас заранее.'],
      ],
      note: [
        'Хозяева Bruma',
        'В восемь мы оставляем завтрак у двери, чтобы вы могли поесть на террасе.',
      ],
      tip: [
        'Если приедете поздно',
        'Фонари на тропинке гаснут в десять вечера. В ящике для ключей висит фонарик.',
      ],
    },
  },
  de: {
    sora: {
      sector: 'Keramikwerkstatt',
      pages: [
        [
          'Ton am Fluss',
          'Im alten Bootshaus drehen wir bei Sora Geschirr in kleinen Serien. Die nächste Scheibe ist frei für Sie.',
        ],
        [
          'Ihre erste Schale',
          'Sie lernen, Ton zu zentrieren, Wände hochzuziehen und den Rand zu formen. Ton und Brand sind inklusive.',
        ],
        [
          'Zu Besuch in der Werkstatt',
          'Folgen Sie dem Kai bis zum blauen Tor. Geöffnet von Mittwoch bis Samstag, 10 bis 18 Uhr.',
        ],
      ],
      facts: ['Töpferscheiben', 'Plätze pro Kurs', 'Eigene Glasuren'],
      steps: [
        ['Zentrieren', 'Halten Sie den Ton mit beiden Händen in der Mitte.'],
        ['Formen', 'Ziehen Sie die Wände hoch und drehen Sie den Fuß ab.'],
        ['Glasieren', 'Wählen Sie die Oberfläche. Wir übernehmen den Brand.'],
      ],
      offers: [
        ['Erste Schale', 'Zwei Stunden an der Scheibe und eine gebrannte Schale.'],
        ['Wochenendset', 'An zwei Vormittagen entstehen Tasse und Untertasse.'],
      ],
      questions: [
        [
          'Wann kann ich mein Stück abholen?',
          'Nach dem zweiten Brand melden wir uns, meist nach drei Wochen.',
        ],
        [
          'Brauche ich Werkzeug?',
          'Wir stellen Schürzen und Werkzeug. Bitte tragen Sie geschlossene Schuhe.',
        ],
      ],
      note: [
        'Aus der Töpferei',
        'Bevor wir den Henkel formen, bitten wir Sie, die Tasse mit beiden Händen zu halten.',
      ],
      tip: [
        'Abholung',
        'Bringen Sie die Nummer Ihrer Kurskarte mit. Wir verpacken alles in Recyclingpapier.',
      ],
    },
    loopline: {
      sector: 'Studio für digitale Produkte',
      pages: [
        [
          'Die erste Minute in der App',
          'Loopline findet heraus, wo neue Nutzer zögern, und testet mit Ihrem Team einen einfacheren Einstieg.',
        ],
        [
          'Wählen Sie einen Sprint',
          'Bringen Sie eine Demo und eine Frage mit. Sie erhalten einen getesteten Prototyp mit Hinweisen für die Entwicklung.',
        ],
        [
          'Übergabe an das Team',
          'Sie erhalten bearbeitbare Dateien, eine Liste der Entscheidungen und die nächsten Tests nach Priorität.',
        ],
      ],
      facts: ['Arbeitstage', 'Interviews', 'Getestete Abläufe'],
      steps: [
        [
          'Ablauf erfassen',
          'Wir verfolgen den Weg von der Anmeldung zur ersten nützlichen Aktion.',
        ],
        ['Prototyp bauen', 'Wir erstellen zwei klickbare Varianten des schwierigsten Schritts.'],
        ['Testen', 'Neue Nutzer probieren beide Varianten aus. Wir dokumentieren die Hürden.'],
      ],
      offers: [
        ['Analyse', 'Kommentierter Ablauf und drei vorrangige Verbesserungen.'],
        ['Designsprint', 'Fünf Tage für Prototyp, Gespräche und Übergabe.'],
      ],
      questions: [
        [
          'Wer behält die Dateien?',
          'Am letzten Tag übertragen wir die Quelldateien in Ihren Arbeitsbereich.',
        ],
        [
          'Kann die Entwicklung teilnehmen?',
          'Laden Sie das Team zur ersten Analyse und zur Abschlussrunde ein.',
        ],
      ],
      note: [
        'Designleitung',
        'Wir fragen zuerst, was jemand tun kann, bevor eine Anleitung nötig ist.',
      ],
      tip: [
        'Nach dem Start',
        'Zwei Wochen nach dem Start besprechen wir in 30 Minuten die Aktivierungszahlen.',
      ],
    },
    bruma: {
      sector: 'Waldhütten',
      pages: [
        [
          'Aufwachen am See',
          'Zwei Holzhütten von Bruma liegen zwischen Kiefern. Ein Pfad durchs Schilf führt zu einer stillen Badestelle.',
        ],
        [
          'Wählen Sie Ihre Hütte',
          'Im Preis pro Nacht sind Bettwäsche, Frühstück und ein Korb Brennholz enthalten.',
        ],
        [
          'Anreise',
          'Biegen Sie an der Steinbrücke ab. Das letzte Stück führt über einen Schotterweg durch den Wald.',
        ],
      ],
      facts: ['Hütten', 'Minuten zum See', 'Hektar Wald'],
      steps: [
        ['Parken', 'Parken Sie an der grünen Scheune.'],
        ['Schlüssel abholen', 'Geben Sie am Holztor den Code aus der Anreisemail ein.'],
        ['Zu Fuß', 'Folgen Sie den nummerierten Laternen zu Ihrer Hütte.'],
      ],
      offers: [
        ['Uferhütte', 'Doppelbett und kleine Terrasse am Wasser.'],
        ['Kiefernhütte', 'Zwei Schlafzimmer und eine überdachte Terrasse für vier.'],
      ],
      questions: [
        ['Wann können wir einchecken?', 'Anreise ab 15 Uhr und Abreise bis 11 Uhr.'],
        [
          'Dürfen wir einen Hund mitbringen?',
          'In der Kiefernhütte ist ein Hund nach Anmeldung willkommen.',
        ],
      ],
      note: [
        'Ihre Gastgeber',
        'Um acht stellen wir das Frühstück vor die Tür, damit Sie draußen essen können.',
      ],
      tip: [
        'Späte Anreise',
        'Um 22 Uhr gehen die Laternen aus. Im Schlüsselkasten hängt eine Taschenlampe.',
      ],
    },
  },
  fr: {
    sora: {
      sector: 'Atelier de céramique',
      pages: [
        [
          'La terre au bord de l’eau',
          'Dans un ancien hangar à bateaux, Sora tourne de petites séries de vaisselle en grès. Un tour vous attend.',
        ],
        [
          'Votre premier bol',
          'Centrez la terre, montez les parois et façonnez le bord. La terre et la cuisson sont comprises.',
        ],
        [
          'Visiter l’atelier',
          'Suivez le quai jusqu’au portail bleu. Nous ouvrons du mercredi au samedi, de 10 h à 18 h.',
        ],
      ],
      facts: ['Tours de potier', 'Places par cours', 'Émaux maison'],
      steps: [
        ['Centrer', 'Stabilisez la terre entre vos mains.'],
        ['Façonner', 'Montez les parois et taillez le pied.'],
        ['Émailler', 'Choisissez la finition. Nous assurons la cuisson.'],
      ],
      offers: [
        ['Premier bol', 'Deux heures au tour et un bol cuit.'],
        ['Duo du week-end', 'Deux matinées pour créer une tasse et sa soucoupe.'],
      ],
      questions: [
        [
          'Quand récupérer ma pièce ?',
          'Nous écrivons après la seconde cuisson, en général au bout de trois semaines.',
        ],
        ['Faut-il des outils ?', 'Outils et tabliers sont fournis. Portez des chaussures fermées.'],
      ],
      note: [
        'La potière',
        'Avant de modeler l’anse, nous vous invitons à tenir la tasse entre vos deux mains.',
      ],
      tip: [
        'Retrait',
        'Apportez le numéro de votre carte de cours. Nous emballons chaque pièce dans du papier recyclé.',
      ],
    },
    loopline: {
      sector: 'Studio de design numérique',
      pages: [
        [
          'La première minute dans l’application',
          'Loopline repère les hésitations des nouveaux utilisateurs et teste un parcours plus simple avec votre équipe.',
        ],
        [
          'Choisir un sprint',
          'Venez avec une démo et une question. Repartez avec un prototype testé et des notes pour le développement.',
        ],
        [
          'Livraison des fichiers',
          'Votre équipe reçoit les sources, le journal des décisions et les prochains tests par ordre de priorité.',
        ],
      ],
      facts: ['Jours ouvrés', 'Entretiens', 'Parcours testés'],
      steps: [
        ['Observer', 'Suivons le parcours de l’inscription à la première action utile.'],
        ['Prototyper', 'Créons deux versions interactives de l’étape la plus difficile.'],
        [
          'Tester',
          'Observons les utilisateurs essayer les deux versions et relevons les obstacles.',
        ],
      ],
      offers: [
        ['Audit de parcours', 'Parcours annoté et trois améliorations prioritaires.'],
        ['Sprint design', 'Cinq jours pour le prototype, les entretiens et la livraison.'],
      ],
      questions: [
        [
          'Qui garde les fichiers ?',
          'Nous transférons les sources dans votre espace le dernier jour.',
        ],
        [
          'Peut-on inviter les développeurs ?',
          'Oui, dès le premier atelier et pour le bilan final.',
        ],
      ],
      note: [
        'Direction du design',
        'Nous commençons par regarder ce que chacun arrive à faire avant de consulter le guide.',
      ],
      tip: [
        'Après le lancement',
        'Deux semaines après la sortie, nous consacrons 30 minutes à vos chiffres d’activation.',
      ],
    },
    bruma: {
      sector: 'Cabanes en forêt',
      pages: [
        [
          'Réveil au bord du lac',
          'Les deux cabanes en bois de Bruma se cachent sous les pins. Un sentier traverse les roseaux jusqu’à une crique tranquille.',
        ],
        [
          'Choisir sa cabane',
          'La nuit comprend le linge, le petit déjeuner et un panier de bois de chauffage.',
        ],
        [
          'Venir chez nous',
          'Quittez la route au pont de pierre. La dernière partie du trajet emprunte une piste en forêt.',
        ],
      ],
      facts: ['Cabanes', 'Minutes jusqu’au lac', 'Hectares de forêt'],
      steps: [
        ['Stationner', 'Garez-vous près de la grange verte.'],
        ['Prendre la clé', 'Au portail en bois, saisissez le code reçu par courriel.'],
        ['Marcher', 'Suivez les lanternes numérotées jusqu’à votre cabane.'],
      ],
      offers: [
        ['La Rive', 'Un lit double et une petite terrasse sur l’eau.'],
        ['Les Pins', 'Deux chambres et une terrasse couverte pour quatre.'],
      ],
      questions: [
        ['Quels sont les horaires ?', 'Arrivée dès 15 h et départ avant 11 h.'],
        ['Les chiens sont-ils admis ?', 'La cabane Les Pins accepte un chien sur demande.'],
      ],
      note: [
        'Vos hôtes',
        'À huit heures, nous déposons le petit déjeuner à la porte pour que vous puissiez manger dehors.',
      ],
      tip: [
        'Arrivée tardive',
        'Les lanternes s’éteignent à 22 h. Une lampe de poche se trouve dans la boîte à clés.',
      ],
    },
  },
  es: {
    sora: {
      sector: 'Taller de cerámica',
      pages: [
        [
          'Barro junto al río',
          'En un antiguo cobertizo de barcas, Sora crea pequeñas series de vajilla de gres. Hay un torno para ti.',
        ],
        [
          'Tu primer cuenco',
          'Aprende a centrar el barro, levantar las paredes y dar forma al borde. Incluye barro y cocción.',
        ],
        [
          'Visita el taller',
          'Sigue el muelle hasta la puerta azul. Abrimos de miércoles a sábado de 10 a 18 h.',
        ],
      ],
      facts: ['Tornos', 'Plazas por clase', 'Esmaltes propios'],
      steps: [
        ['Centrar', 'Sujeta el barro en el centro con ambas manos.'],
        ['Modelar', 'Levanta las paredes y recorta la base.'],
        ['Esmaltar', 'Elige el acabado. Nosotros nos ocupamos de la cocción.'],
      ],
      offers: [
        ['Primer cuenco', 'Dos horas al torno y un cuenco cocido.'],
        ['Dúo de fin de semana', 'Dos mañanas para hacer una taza y su plato.'],
      ],
      questions: [
        [
          '¿Cuándo recojo la pieza?',
          'Avisamos tras la segunda cocción, normalmente en tres semanas.',
        ],
        ['¿Necesito herramientas?', 'Tenemos herramientas y delantales. Ven con calzado cerrado.'],
      ],
      note: [
        'La ceramista',
        'Antes de modelar el asa te pedimos que sujetes la taza con ambas manos.',
      ],
      tip: [
        'Recogida',
        'Trae el número de tu tarjeta de clase. Envolvemos cada pieza en papel reciclado.',
      ],
    },
    loopline: {
      sector: 'Estudio de producto digital',
      pages: [
        [
          'El primer minuto en la aplicación',
          'Loopline detecta dónde dudan los nuevos usuarios y prueba un recorrido más claro con tu equipo.',
        ],
        [
          'Elige un sprint',
          'Trae una demo y una pregunta. Te llevas un prototipo probado y notas para desarrollo.',
        ],
        [
          'Entrega al equipo',
          'Recibes archivos editables, un registro de decisiones y una lista priorizada de pruebas.',
        ],
      ],
      facts: ['Días laborables', 'Entrevistas', 'Recorridos probados'],
      steps: [
        ['Trazar', 'Seguimos el camino desde el registro hasta la primera acción útil.'],
        ['Construir', 'Creamos dos versiones interactivas del paso más difícil.'],
        [
          'Probar',
          'Observamos a nuevos usuarios probar ambas versiones y anotamos los obstáculos.',
        ],
      ],
      offers: [
        ['Revisión', 'Recorrido comentado y tres mejoras prioritarias.'],
        ['Sprint de diseño', 'Cinco días de prototipos, entrevistas y entrega.'],
      ],
      questions: [
        [
          '¿Quién se queda los archivos?',
          'El último día transferimos los originales a tu espacio de trabajo.',
        ],
        [
          '¿Puede participar desarrollo?',
          'Invita al equipo al primer taller y a la revisión final.',
        ],
      ],
      note: [
        'Dirección de diseño',
        'Primero vemos qué consigue hacer una persona antes de necesitar una guía.',
      ],
      tip: [
        'Tras el lanzamiento',
        'Dos semanas después dedicamos 30 minutos a revisar los datos de activación.',
      ],
    },
    bruma: {
      sector: 'Cabañas en el bosque',
      pages: [
        [
          'Despierta junto al lago',
          'Dos cabañas de madera entre los pinos de Bruma. Un sendero entre juncos lleva a una cala tranquila.',
        ],
        ['Elige tu cabaña', 'Cada noche incluye ropa de cama, desayuno y una cesta de leña.'],
        [
          'Cómo llegar',
          'Sal de la carretera en el puente de piedra. El último tramo es una pista de grava entre los árboles.',
        ],
      ],
      facts: ['Cabañas', 'Minutos hasta el lago', 'Hectáreas de bosque'],
      steps: [
        ['Aparca', 'Deja el coche junto al granero verde.'],
        ['Recoge la llave', 'Introduce el código de tu mensaje en la puerta de madera.'],
        ['Camina', 'Sigue los faroles numerados hasta tu cabaña.'],
      ],
      offers: [
        ['Orilla', 'Una cama doble y una terraza junto al agua.'],
        ['Pino', 'Dos habitaciones y una terraza cubierta para cuatro.'],
      ],
      questions: [
        ['¿Cuál es el horario?', 'Entrada desde las 15 h y salida antes de las 11 h.'],
        ['¿Se admiten perros?', 'En Pino aceptamos un perro con aviso previo.'],
      ],
      note: [
        'Tus anfitriones',
        'Dejamos el desayuno a las ocho en la puerta para que puedas comer en la terraza.',
      ],
      tip: [
        'Si llegas tarde',
        'Los faroles se apagan a las diez. Hay una linterna en la caja de las llaves.',
      ],
    },
  },
  pt: {
    sora: {
      sector: 'Ateliê de cerâmica',
      pages: [
        [
          'Argila à beira do rio',
          'Em um antigo galpão de barcos, a Sora cria pequenas séries de louça em grés. Há um torno à sua espera.',
        ],
        [
          'Sua primeira tigela',
          'Aprenda a centralizar a argila, levantar as paredes e moldar a borda. Argila e queima incluídas.',
        ],
        [
          'Visite o ateliê',
          'Siga pelo cais até o portão azul. Abrimos de quarta a sábado, das 10h às 18h.',
        ],
      ],
      facts: ['Tornos', 'Vagas por turma', 'Esmaltes próprios'],
      steps: [
        ['Centralizar', 'Mantenha a argila no centro com as duas mãos.'],
        ['Moldar', 'Levante as paredes e apare a base.'],
        ['Esmaltar', 'Escolha o acabamento. Cuidamos da queima.'],
      ],
      offers: [
        ['Primeira tigela', 'Duas horas no torno e uma tigela queimada.'],
        ['Dupla de fim de semana', 'Duas manhãs para criar uma xícara e um pires.'],
      ],
      questions: [
        ['Quando retiro minha peça?', 'Avisamos após a segunda queima, em geral em três semanas.'],
        ['Preciso de ferramentas?', 'Fornecemos ferramentas e aventais. Use calçados fechados.'],
      ],
      note: [
        'A ceramista',
        'Antes de moldar a alça, pedimos que segure a xícara com as duas mãos.',
      ],
      tip: [
        'Retirada',
        'Traga o número do seu cartão de aula. Embalamos cada peça em papel reciclado.',
      ],
    },
    loopline: {
      sector: 'Estúdio de produtos digitais',
      pages: [
        [
          'O primeiro minuto no aplicativo',
          'A Loopline identifica onde novos usuários hesitam e testa um caminho mais simples com sua equipe.',
        ],
        [
          'Escolha um sprint',
          'Traga uma demonstração e uma pergunta. Receba um protótipo testado e notas para o desenvolvimento.',
        ],
        [
          'Entrega à equipe',
          'Sua equipe recebe arquivos editáveis, um registro de decisões e uma lista de testes por prioridade.',
        ],
      ],
      facts: ['Dias úteis', 'Entrevistas', 'Fluxos testados'],
      steps: [
        ['Mapear', 'Seguimos o caminho do cadastro até a primeira ação útil.'],
        ['Criar', 'Construímos duas versões interativas da etapa mais difícil.'],
        ['Testar', 'Observamos novos usuários nas duas versões e anotamos os obstáculos.'],
      ],
      offers: [
        ['Análise do fluxo', 'Percurso comentado e três melhorias prioritárias.'],
        ['Sprint de design', 'Cinco dias de prototipagem, entrevistas e entrega.'],
      ],
      questions: [
        [
          'Quem fica com os arquivos?',
          'No último dia, transferimos os originais para seu espaço de trabalho.',
        ],
        [
          'A equipe técnica pode participar?',
          'Convide a equipe para a primeira oficina e a revisão final.',
        ],
      ],
      note: [
        'Direção de design',
        'Começamos pelo que uma pessoa consegue fazer antes de precisar de um guia.',
      ],
      tip: [
        'Após o lançamento',
        'Duas semanas depois, reservamos 30 minutos para avaliar os dados de ativação.',
      ],
    },
    bruma: {
      sector: 'Cabanas na floresta',
      pages: [
        [
          'Acorde perto do lago',
          'Duas cabanas de madeira entre os pinheiros da Bruma. Uma trilha entre os juncos leva a uma enseada tranquila.',
        ],
        [
          'Escolha sua cabana',
          'A diária inclui roupa de cama, café da manhã e uma cesta de lenha.',
        ],
        [
          'Como chegar',
          'Saia da estrada na ponte de pedra. O trecho final é uma via de cascalho entre as árvores.',
        ],
      ],
      facts: ['Cabanas', 'Minutos até o lago', 'Hectares de floresta'],
      steps: [
        ['Estacione', 'Deixe o carro junto ao celeiro verde.'],
        ['Pegue a chave', 'Digite o código da sua mensagem no portão de madeira.'],
        ['Caminhe', 'Siga as lanternas numeradas até sua cabana.'],
      ],
      offers: [
        ['Margem', 'Cama de casal e um pequeno deque à beira da água.'],
        ['Pinheiro', 'Dois quartos e um terraço coberto para quatro.'],
      ],
      questions: [
        ['Quais são os horários?', 'Entrada a partir das 15h e saída até as 11h.'],
        ['Posso levar meu cachorro?', 'A cabana Pinheiro aceita um cachorro com aviso prévio.'],
      ],
      note: [
        'Seus anfitriões',
        'Deixamos o café às oito na porta para que você possa comer no deque.',
      ],
      tip: [
        'Chegadas tardias',
        'As luzes da trilha se apagam às 22h. Há uma lanterna na caixa de chaves.',
      ],
    },
  },
  zh: {
    sora: {
      sector: '陶艺工坊',
      pages: [
        ['河畔的陶土', 'Sora 在一座老船库里小批量制作炻器餐具。下一台拉坯机留给你。'],
        ['亲手做一只碗', '学习定中心、提拉碗壁和修整碗口。费用含陶土和烧制。'],
        ['到访工坊', '沿码头走到蓝色大门。周三至周六上午十点至下午六点开放。'],
      ],
      facts: ['拉坯机数量', '每班人数', '自制釉色'],
      steps: [
        ['定中心', '用双手将泥团稳在转盘中心。'],
        ['塑形', '提拉碗壁，修整碗底。'],
        ['上釉', '选好釉色，烧制交给我们。'],
      ],
      offers: [
        ['第一只碗', '两小时拉坯课程，含一只碗的烧制。'],
        ['周末杯碟套装', '用两个上午制作一只杯子和配套的杯碟。'],
      ],
      questions: [
        ['何时可取作品？', '第二次烧制完成后会发消息通知，通常需要三周。'],
        ['要自带工具吗？', '工坊提供工具和围裙，请穿包头鞋。'],
      ],
      note: ['陶艺师的话', '制作杯柄前，我们会请你先用双手捧起杯子。'],
      tip: ['领取作品', '请出示课程卡上的编号。我们会用再生纸包装每件作品。'],
    },
    loopline: {
      sector: '数字产品设计工作室',
      pages: [
        ['使用应用的第一分钟', 'Loopline 帮助软件团队找到新用户犹豫的环节，测试更顺畅的入门流程。'],
        ['选择设计冲刺', '带来一个可演示的产品和一个问题。我们将交付经过测试的原型和开发说明。'],
        ['设计交付', '团队会收到可编辑源文件、决策记录和按优先级排列的后续测试清单。'],
      ],
      facts: ['工作日', '用户访谈', '已测试的流程'],
      steps: [
        ['梳理', '从注册开始，追踪用户首次完成有用操作的路径。'],
        ['制作', '为最难的一步制作两个可点击的交互版本。'],
        ['测试', '观察新用户试用两个版本，记录遇到的障碍。'],
      ],
      offers: [
        ['流程评审', '逐步标注使用流程，提出三项优先改进建议。'],
        ['设计冲刺', '五天内完成原型、访谈和交付。'],
      ],
      questions: [
        ['源文件归谁？', '最后一天，我们会将源文件转移到你的工作区。'],
        ['开发人员能参加吗？', '欢迎他们参加首次流程梳理和最后的评审。'],
      ],
      note: ['设计负责人', '我们先观察一个人在查看帮助文档前能独立完成哪些操作。'],
      tip: ['上线之后', '发布两周后，我们将一起用半小时回顾用户激活数据。'],
    },
    bruma: {
      sector: '森林木屋',
      pages: [
        ['在湖边醒来', 'Bruma 的两栋木屋坐落在松林间。穿过芦苇小径就能到达安静的游泳区。'],
        ['选择木屋', '每晚房费包含床品、早餐和一篮柴火。'],
        ['抵达路线', '在石桥处离开主路，最后一段是穿越森林的碎石路。'],
      ],
      facts: ['木屋数量', '步行至湖边的分钟数', '林地面积（公顷）'],
      steps: [
        ['停车', '将车停在绿色谷仓旁。'],
        ['取钥匙', '在木门处输入抵达短信中的密码。'],
        ['步行', '沿着标有房号的灯笼走到木屋。'],
      ],
      offers: [
        ['湖岸小屋', '一张双人床和临水的小露台。'],
        ['松林小屋', '两间卧室，带有供四人使用的遮顶露台。'],
      ],
      questions: [
        ['几点入住？', '下午三点后入住，上午十一点前退房。'],
        ['可以带狗吗？', '提前告知后，松林小屋可接待一只狗。'],
      ],
      note: ['屋主的话', '我们会在早上八点把早餐送到门口，方便你在露台用餐。'],
      tip: ['晚间抵达', '小径灯光晚上十点熄灭。钥匙箱里有手电筒。'],
    },
  },
  ja: {
    sora: {
      sector: '陶芸工房',
      pages: [
        [
          '川辺で土に触れる',
          '古い船小屋を改装した Sora では、少量ずつ器を作っています。隣のろくろで一緒に作りませんか。',
        ],
        [
          '初めてのおわん',
          '土の中心を出し、器の側面を立ち上げて縁を整えます。粘土代と焼成費込みです。',
        ],
        [
          '工房への道',
          '川沿いを青い門までお進みください。水曜から土曜の午前10時から午後6時まで営業しています。',
        ],
      ],
      facts: ['ろくろの台数', 'クラスの定員', '自家製の釉薬'],
      steps: [
        ['芯出し', '両手で土をろくろの中心に固定します。'],
        ['成形', '側面を引き上げ、高台を削ります。'],
        ['施釉', '釉薬をお選びください。焼成はお任せください。'],
      ],
      offers: [
        ['初めてのおわん', 'ろくろ体験2時間とおわん1点の焼成。'],
        ['週末の器セット', '午前中の教室に2回通い、カップと受け皿を作ります。'],
      ],
      questions: [
        ['受け取りはいつですか？', '通常3週間ほどで本焼きが終わり次第ご連絡します。'],
        [
          '道具は必要ですか？',
          '道具とエプロンを用意しています。つま先の隠れる靴でお越しください。',
        ],
      ],
      note: ['陶芸家より', '取っ手を作る前に、両手でカップを包んでみてもらいます。'],
      tip: ['作品の受け取り', '受講カードの番号をお知らせください。再生紙で一つずつ包みます。'],
    },
    loopline: {
      sector: 'デジタルプロダクト設計',
      pages: [
        [
          'アプリを開いた最初の1分',
          'Loopline は初めて使う人が迷う場所を見つけ、より分かりやすい流れをチームと検証します。',
        ],
        [
          'スプリントを選ぶ',
          '動くデモと課題を一つお持ちください。検証済みの試作と開発者向けの資料をお渡しします。',
        ],
        [
          'デザインの引き継ぎ',
          '編集可能なファイル、判断の記録、優先順位を付けたテスト一覧をお届けします。',
        ],
      ],
      facts: ['営業日', 'ユーザーインタビュー', '検証した操作フロー'],
      steps: [
        ['整理', '登録から最初の目的を達成するまでの流れを追います。'],
        ['試作', '最も難しい操作を二つの試作で再現します。'],
        ['検証', '初めての人が両方を使う様子を観察し、つまずきを記録します。'],
      ],
      offers: [
        ['フロー診断', '操作ごとのコメントと優先すべき三つの改善案。'],
        ['デザインスプリント', '5日間で試作とインタビュー、引き継ぎまで行います。'],
      ],
      questions: [
        ['ファイルは誰が管理しますか？', '最終日に元ファイルをお客様の作業環境に移します。'],
        ['開発者も参加できますか？', '最初の設計会と最終レビューにぜひご参加ください。'],
      ],
      note: ['デザイン責任者', 'まずは説明書を読まずにどこまで操作できるかを見ます。'],
      tip: ['公開後', '公開から2週間後、30分のお打ち合わせで利用開始のデータを確認します。'],
    },
    bruma: {
      sector: '森のコテージ',
      pages: [
        [
          '湖畔で迎える朝',
          'Bruma の木造コテージは松林の中に2棟。葦の間の小道を抜けると静かな水泳スポットです。',
        ],
        ['コテージを選ぶ', '宿泊料金には寝具、朝食、薪ひとかごが含まれます。'],
        ['アクセス', '石橋の手前で幹線道路を曲がり、最後は森の中の砂利道を通ります。'],
      ],
      facts: ['コテージの棟数', '湖までの徒歩時間（分）', '森の広さ（ヘクタール）'],
      steps: [
        ['駐車', '緑の納屋の横に車を停めてください。'],
        ['鍵の受け取り', '木の門でご案内メールの暗証番号を入力します。'],
        ['徒歩', '番号の付いたランタンをたどるとコテージに着きます。'],
      ],
      offers: [
        ['湖畔の棟', 'ダブルベッドと水辺の小さなデッキ。'],
        ['松の棟', '寝室が二つ、4人用の屋根付きテラスがあります。'],
      ],
      questions: [
        ['チェックインは何時ですか？', '午後3時以降に到着し、午前11時までにご出発ください。'],
        ['犬を連れて行けますか？', '松の棟は事前連絡で犬1匹までお泊まりいただけます。'],
      ],
      note: ['宿主より', '朝食は8時に玄関へお届けします。デッキでお楽しみください。'],
      tip: ['遅いご到着', '小道の照明は午後10時に消えます。鍵箱の中に懐中電灯があります。'],
    },
  },
  ar: {
    sora: {
      sector: 'ورشة خزف',
      pages: [
        [
          'الطين على ضفة النهر',
          'في مرأب قوارب قديم نصنع في Sora دفعات صغيرة من الأواني الحجرية. عجلة الخزف التالية لك.',
        ],
        [
          'اصنع وعاءك الأول',
          'تعلّم تثبيت الطين ورفع الجدران وتشكيل الحافة. السعر يشمل الطين والحرق.',
        ],
        [
          'زيارة الورشة',
          'اتبع الرصيف حتى البوابة الزرقاء. نفتح من الأربعاء إلى السبت من العاشرة صباحًا حتى السادسة مساءً.',
        ],
      ],
      facts: ['عجلات خزف', 'مقاعد في كل حصة', 'طلاءات خاصة'],
      steps: [
        ['التثبيت', 'ثبّت الطين بكلتا يديك في وسط العجلة.'],
        ['التشكيل', 'ارفع الجدران وشذّب القاعدة.'],
        ['التزجيج', 'اختر الطلاء واترك لنا مهمة الحرق.'],
      ],
      offers: [
        ['الوعاء الأول', 'ساعتان على العجلة وحرق وعاء واحد.'],
        ['طقم نهاية الأسبوع', 'صباحان لصنع فنجان وصحن متناسقين.'],
      ],
      questions: [
        ['متى أستلم عملي؟', 'نرسل رسالة بعد الحرق الثاني، عادة بعد ثلاثة أسابيع.'],
        ['هل أحتاج إلى أدوات؟', 'نوفر الأدوات والمآزر. ارتدِ حذاءً مغلقًا.'],
      ],
      note: ['من الخزّافة', 'قبل تشكيل المقبض نطلب منك أن تحتضن الفنجان بكلتا يديك.'],
      tip: ['استلام الأعمال', 'أحضر الرقم المسجل على بطاقة الحصة. نغلف كل قطعة بورق معاد تدويره.'],
    },
    loopline: {
      sector: 'استوديو منتجات رقمية',
      pages: [
        [
          'الدقيقة الأولى في التطبيق',
          'يساعد Loopline فرق البرمجيات على اكتشاف مواضع تردد المستخدمين الجدد واختبار مسار أوضح.',
        ],
        [
          'اختر دورة التصميم',
          'أحضر نسخة تجريبية وسؤالًا واحدًا. تستلم نموذجًا مختبرًا وملاحظات للمطورين.',
        ],
        [
          'تسليم التصميم',
          'يحصل فريقك على ملفات قابلة للتعديل وسجل القرارات وقائمة اختبارات مرتبة حسب الأولوية.',
        ],
      ],
      facts: ['أيام عمل', 'مقابلات مع مستخدمين', 'مسارات مختبرة'],
      steps: [
        ['رسم المسار', 'نتتبع الخطوات من التسجيل إلى أول إجراء مفيد.'],
        ['بناء النموذج', 'ننشئ نسختين تفاعليتين من أصعب خطوة.'],
        ['الاختبار', 'نراقب تجربة المستخدمين الجدد للنسختين ونسجل العقبات.'],
      ],
      offers: [
        ['مراجعة المسار', 'شرح لكل خطوة وثلاثة تحسينات ذات أولوية.'],
        ['دورة تصميم', 'خمسة أيام للنمذجة والمقابلات والتسليم.'],
      ],
      questions: [
        ['لمن تعود الملفات؟', 'ننقل الملفات الأصلية إلى مساحة عملك في اليوم الأخير.'],
        ['هل يمكن للمطورين المشاركة؟', 'ادعهم إلى الجلسة الأولى والمراجعة النهائية.'],
      ],
      note: ['مدير التصميم', 'نسأل أولًا عما يستطيع الشخص إنجازه قبل الرجوع إلى دليل الاستخدام.'],
      tip: ['بعد الإطلاق', 'بعد أسبوعين من الإصدار نلتقي نصف ساعة لنراجع بيانات التفعيل.'],
    },
    bruma: {
      sector: 'أكواخ الغابة',
      pages: [
        [
          'صباح على ضفاف البحيرة',
          'يقع كوخان خشبيان بين أشجار الصنوبر في Bruma. يقود درب بين القصب إلى مكان هادئ للسباحة.',
        ],
        ['اختر كوخك', 'تشمل الليلة بياضات الأسرّة والإفطار وسلة من الحطب.'],
        [
          'الوصول إلينا',
          'انعطف عند الجسر الحجري. يمتد الجزء الأخير من الطريق فوق الحصى وسط الغابة.',
        ],
      ],
      facts: ['أكواخ', 'دقائق إلى البحيرة', 'هكتارات من الغابة'],
      steps: [
        ['موقف السيارات', 'اترك السيارة قرب الحظيرة الخضراء.'],
        ['المفتاح', 'أدخل رمز رسالة الوصول عند البوابة الخشبية.'],
        ['المشي', 'اتبع الفوانيس المرقمة حتى كوخك.'],
      ],
      offers: [
        ['كوخ الشاطئ', 'سرير مزدوج وشرفة صغيرة تطل على الماء.'],
        ['كوخ الصنوبر', 'غرفتا نوم وشرفة مغطاة لأربعة أشخاص.'],
      ],
      questions: [
        ['متى يمكن تسجيل الدخول؟', 'الوصول من الثالثة مساءً والمغادرة قبل الحادية عشرة صباحًا.'],
        ['هل يمكن إحضار كلب؟', 'نستقبل كلبًا واحدًا في كوخ الصنوبر بعد إشعار مسبق.'],
      ],
      note: ['مضيفوك', 'نترك الإفطار عند الباب في الثامنة لتتناوله على الشرفة.'],
      tip: ['الوصول المتأخر', 'تنطفئ الفوانيس في العاشرة مساءً. داخل صندوق المفاتيح مصباح يدوي.'],
    },
  },
  hi: {
    sora: {
      sector: 'मिट्टी के बर्तनों की कार्यशाला',
      pages: [
        [
          'नदी किनारे मिट्टी का काम',
          'पुराने नावघर में Sora छोटी खेप में पत्थर जैसे पक्के बर्तन बनाता है। अगला चाक आपके लिए है।',
        ],
        [
          'अपनी पहली कटोरी बनाएँ',
          'मिट्टी को बीच में रखना, दीवारें उठाना और किनारा बनाना सीखें। मिट्टी और भट्ठी का खर्च शामिल है।',
        ],
        [
          'कार्यशाला में आएँ',
          'घाट के किनारे नीले फाटक तक चलें। बुधवार से शनिवार सुबह 10 से शाम 6 बजे तक खुला है।',
        ],
      ],
      facts: ['चाक', 'प्रति कक्षा सीटें', 'अपने ग्लेज़'],
      steps: [
        ['बीच में रखें', 'दोनों हाथों से मिट्टी को चाक के बीच में स्थिर रखें।'],
        ['आकार दें', 'दीवारें उठाएँ और तली को तराशें।'],
        ['ग्लेज़ चुनें', 'ऊपरी परत चुनें। भट्ठी में हम पकाएँगे।'],
      ],
      offers: [
        ['पहली कटोरी', 'चाक पर दो घंटे और एक पकी हुई कटोरी।'],
        ['सप्ताहांत का सेट', 'दो सुबह में एक कप और उसकी तश्तरी बनाएँ।'],
      ],
      questions: [
        [
          'अपना बर्तन कब ले सकता हूँ?',
          'दूसरी बार पकाने के बाद संदेश भेजेंगे, आमतौर पर तीन हफ़्ते में।',
        ],
        ['क्या औज़ार लाने होंगे?', 'हम औज़ार और एप्रन देते हैं। बंद जूते पहनें।'],
      ],
      note: [
        'कुम्हार की बात',
        'हैंडल बनाने से पहले हम आपसे कप को दोनों हथेलियों में पकड़ने को कहते हैं।',
      ],
      tip: [
        'बर्तन लेते समय',
        'अपने कक्षा कार्ड का नंबर लाएँ। हर बर्तन हम पुनर्चक्रित कागज़ में लपेटते हैं।',
      ],
    },
    loopline: {
      sector: 'डिजिटल उत्पाद स्टूडियो',
      pages: [
        [
          'ऐप का पहला मिनट',
          'Loopline पता लगाता है कि नए उपयोगकर्ता कहाँ रुकते हैं और टीम के साथ आसान रास्ता आज़माता है।',
        ],
        [
          'डिज़ाइन स्प्रिंट चुनें',
          'चलता हुआ डेमो और एक सवाल लाएँ। जाँचा हुआ प्रोटोटाइप और डेवलपर के लिए नोट्स पाएँ।',
        ],
        [
          'टीम को सौंपना',
          'आपकी टीम को संपादन योग्य फ़ाइलें, निर्णयों का रिकॉर्ड और प्राथमिकता के अनुसार जाँच सूची मिलेगी।',
        ],
      ],
      facts: ['कार्य दिवस', 'उपयोगकर्ता साक्षात्कार', 'जाँचे गए रास्ते'],
      steps: [
        ['रास्ता समझें', 'पंजीकरण से पहले उपयोगी काम तक हर कदम देखें।'],
        ['नमूने बनाएँ', 'सबसे कठिन कदम के दो इंटरैक्टिव रूप तैयार करें।'],
        ['जाँचें', 'नए लोगों को दोनों रूपों का इस्तेमाल करते देखें और मुश्किलें लिखें।'],
      ],
      offers: [
        ['फ़्लो की समीक्षा', 'हर कदम पर टिप्पणी और तीन ज़रूरी सुधार।'],
        ['डिज़ाइन स्प्रिंट', 'प्रोटोटाइप, बातचीत और हस्तांतरण के पाँच दिन।'],
      ],
      questions: [
        ['फ़ाइलें किसके पास रहेंगी?', 'अंतिम दिन मूल फ़ाइलें आपके कार्यक्षेत्र में डाल देंगे।'],
        ['क्या डेवलपर शामिल हो सकते हैं?', 'उन्हें पहली बैठक और अंतिम समीक्षा में बुलाएँ।'],
      ],
      note: [
        'डिज़ाइन प्रमुख',
        'हम पहले देखते हैं कि निर्देश पढ़ने से पहले कोई व्यक्ति क्या कर सकता है।',
      ],
      tip: ['लॉन्च के बाद', 'रिलीज़ के दो हफ़्ते बाद आधे घंटे में सक्रियण के आँकड़े साथ देखेंगे।'],
    },
    bruma: {
      sector: 'जंगल की कुटिया',
      pages: [
        [
          'झील किनारे सुबह',
          'Bruma की लकड़ी की दो कुटिया चीड़ के बीच हैं। सरकंडों के बीच की पगडंडी तैरने की शांत जगह तक जाती है।',
        ],
        ['अपनी कुटिया चुनें', 'हर रात के शुल्क में चादरें, नाश्ता और एक टोकरी जलावन शामिल हैं।'],
        [
          'कैसे पहुँचें',
          'पत्थर के पुल पर मुख्य सड़क से मुड़ें। अंतिम हिस्सा जंगल की कच्ची सड़क है।',
        ],
      ],
      facts: ['कुटिया', 'झील तक के मिनट', 'हेक्टेयर जंगल'],
      steps: [
        ['पार्किंग', 'गाड़ी हरे खलिहान के पास छोड़ें।'],
        ['चाबी लें', 'लकड़ी के फाटक पर संदेश में मिला कोड डालें।'],
        ['पैदल चलें', 'नंबर वाली लालटेन के सहारे कुटिया तक जाएँ।'],
      ],
      offers: [
        ['किनारे की कुटिया', 'डबल बेड और पानी के पास छोटा बरामदा।'],
        ['चीड़ की कुटिया', 'दो कमरे और चार लोगों के लिए ढका हुआ बरामदा।'],
      ],
      questions: [
        ['कब आ सकते हैं?', 'दोपहर 3 बजे से आएँ और सुबह 11 बजे तक विदा लें।'],
        ['क्या कुत्ता साथ ला सकते हैं?', 'पहले बताने पर चीड़ की कुटिया में एक कुत्ता ला सकते हैं।'],
      ],
      note: [
        'आपके मेज़बान',
        'सुबह आठ बजे नाश्ता दरवाज़े पर रख देते हैं ताकि आप बरामदे में खा सकें।',
      ],
      tip: [
        'देर से आने पर',
        'रात दस बजे पगडंडी की बत्तियाँ बुझती हैं। चाबी के डिब्बे में टॉर्च है।',
      ],
    },
  },
};
