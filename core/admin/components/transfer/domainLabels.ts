import type { LocaleCode } from '@/lib/i18n';

export const domainLabels = {
  en: {
    wpBatches: 'WordPress in batches',
    wpType: 'WordPress content',
    wpBoth: 'Posts and pages',
    wpPosts: 'Posts',
    wpPages: 'Pages',
    wpTotal: 'WordPress total',
    wpIncluded: 'In preview',
    wpSkipped: 'Skipped',
    wpRemaining: 'Not yet checked',
    wpIncomplete:
      'Preview limit reached. For a full site, start a new transfer with “WordPress in batches”. Repeating this preview starts from the beginning.',
    wpEmpty:
      'No public items of this type were found. Remove the verification code and start a new transfer to change your selection.',
    copy: 'Copy',
    cleanupFailed:
      'Could not confirm deletion of private files. The session expires automatically.',
    source: 'Source',
    domain: 'From a website',
    site: 'Verify control of the source site',
    hint: 'Enter a public HTTPS site. We check your proof before reading public WordPress posts and pages or a feed. Starting a new session replaces your previous one.',
    address: 'Site address',
    method: 'Verification method',
    rights:
      'I am authorized to migrate this site and its content and to process any personal data included in the transfer.',
    request: 'Get verification code',
    until: 'Valid until',
    dns: 'DNS TXT',
    file: 'Text file',
    meta: 'HTML meta tag',
    wordpress: 'WordPress plugin',
    api: 'One-time API code',
    dnsHint: 'Create a TXT record with the name and value below. Allow time for DNS updates.',
    fileHint: 'Serve a text/plain file at this address containing only the line below.',
    metaHint: 'Insert the tag below into the <head> of the home page.',
    wordpressHint:
      'Download the plugin to wp-content/plugins, activate it and enter the code under Settings → MDHAPS.',
    apiHint:
      'Configure a GET request to this URL to return exactly the JSON below as application/json.',
    remove: 'Keep the proof in place until the scan finishes. Remove it if you cancel.',
    verify: 'Verify site',
    verified: 'Verified',
    scanHint:
      'Only public content is read. Select what to review in private. No drafts will be created yet.',
    limit: 'Maximum items (1–1,000)',
    path: 'Feed path from the domain root',
    photo:
      'I agree to copy images to private storage for review. Up to 100 images of 8 MiB and 25 MP each, 32 MiB in total.',
    scan: 'Prepare preview',
    requests: 'Requests to the source',
    cleanup:
      'The scan is complete. Remove the verification record, file, tag, plugin or API response from the source site.',
    images: 'Private images',
    exposure:
      'Only selected items become drafts. Images used in those drafts will be accessible by direct link immediately, even before publication.',
    invalidSite:
      'Enter a public HTTPS site on port 443 without credentials, query parameters or a fragment. Check the installation path.',
    proofFailed:
      'Could not verify the site. Check the location and exact value of the code. Five attempts allowed.',
    expired: 'This session expired or was replaced. Start a new import.',
    unavailable: 'Could not read the public source. Check access, site address and feed path.',
    busy: 'Transfer temporarily unavailable. Try again shortly.',
    limited: 'Transfer limit reached. Reduce the number of items or images and try again.',
    invalidMedia: 'Image unavailable or invalid. Check its format and size.',
  },
  ru: {
    wpBatches: 'WordPress по частям',
    wpType: 'Материалы WordPress',
    wpBoth: 'Записи и страницы',
    wpPosts: 'Записи',
    wpPages: 'Страницы',
    wpTotal: 'Всего в WordPress',
    wpIncluded: 'В предпросмотре',
    wpSkipped: 'Пропущено',
    wpRemaining: 'Вне проверки',
    wpIncomplete:
      'Достигнут лимит предпросмотра. Для переноса всего сайта начните новый сеанс в режиме «WordPress по частям». Повторный предпросмотр начнётся с первого материала.',
    wpEmpty:
      'Открытых материалов выбранного типа нет. Удалите код подтверждения и начните новый перенос, чтобы изменить выбор.',
    copy: 'Скопировать',
    cleanupFailed:
      'Не удалось подтвердить удаление временных файлов. Сеанс завершится автоматически.',
    source: 'Источник',
    domain: 'С сайта',
    site: 'Подтверждение доступа к исходному сайту',
    hint: 'Укажите общедоступный сайт с HTTPS. Только после проверки доступа мы прочитаем открытые записи и страницы WordPress или ленту. Новый сеанс заменит предыдущий.',
    address: 'Адрес сайта',
    method: 'Способ подтверждения',
    rights:
      'У меня есть право перенести этот сайт и его материалы и обрабатывать персональные данные, которые могут в них содержаться.',
    request: 'Получить код',
    until: 'Действует до',
    dns: 'Запись TXT в DNS',
    file: 'Текстовый файл',
    meta: 'Метатег HTML',
    wordpress: 'Плагин WordPress',
    api: 'Одноразовый код для API',
    dnsHint: 'Создайте запись TXT с указанными ниже именем и значением. Дождитесь обновления DNS.',
    fileHint:
      'Разместите по указанному адресу файл типа text/plain с единственной строкой, приведённой ниже.',
    metaHint: 'Добавьте этот тег в <head> главной страницы.',
    wordpressHint:
      'Скачайте плагин в wp-content/plugins, активируйте его и введите код в разделе «Настройки → MDHAPS».',
    apiHint:
      'Настройте ответ на GET по указанному адресу. Верните в точности приведённый ниже JSON с типом application/json.',
    remove: 'Оставьте подтверждение на сайте до конца проверки материалов. При отмене удалите его.',
    verify: 'Проверить доступ',
    verified: 'Доступ к сайту подтверждён',
    scanHint:
      'Мы прочитаем только открытые материалы. Выберите, что показать в закрытом предпросмотре. Черновики пока не создаются.',
    limit: 'Число материалов (от 1 до 1 000)',
    path: 'Путь к ленте от корня домена',
    photo:
      'Разрешаю скопировать изображения в закрытое хранилище для просмотра. До 100 файлов по 8 МиБ и 25 Мп, всего до 32 МиБ.',
    scan: 'Подготовить предпросмотр',
    requests: 'Запросов к источнику',
    cleanup:
      'Проверка материалов завершена. Удалите на исходном сайте запись DNS, файл, тег, плагин или ответ API, который использовали для подтверждения.',
    images: 'Изображения в закрытом хранилище',
    exposure:
      'В черновики попадут только выбранные материалы. Использованные в них изображения станут доступны по прямым ссылкам сразу, ещё до публикации.',
    invalidSite:
      'Укажите общедоступный сайт с HTTPS на порту 443 без данных для входа, параметров и фрагмента. Проверьте путь к сайту.',
    proofFailed:
      'Не удалось подтвердить доступ к сайту. Проверьте расположение и точное значение кода. Всего доступно пять попыток.',
    expired: 'Сеанс истёк или заменён новым. Начните перенос заново.',
    unavailable:
      'Не удалось прочитать открытые материалы. Проверьте доступ, адрес сайта и путь к ленте.',
    busy: 'Перенос временно недоступен. Повторите попытку чуть позже.',
    limited:
      'Достигнут лимит переноса. Уменьшите число материалов или изображений и повторите попытку.',
    invalidMedia: 'Изображение недоступно или повреждено. Проверьте формат и размер.',
  },
  de: {
    wpBatches: 'WordPress in Etappen',
    wpType: 'WordPress-Inhalte',
    wpBoth: 'Beiträge und Seiten',
    wpPosts: 'Beiträge',
    wpPages: 'Seiten',
    wpTotal: 'In WordPress insgesamt',
    wpIncluded: 'In der Vorschau',
    wpSkipped: 'Übersprungen',
    wpRemaining: 'Noch nicht geprüft',
    wpIncomplete:
      'Das Vorschaulimit ist erreicht. Starten Sie für die gesamte Website eine neue Übertragung mit „WordPress in Etappen“. Die Vorschau beginnt beim erneuten Aufruf von vorn.',
    wpEmpty:
      'Keine öffentlichen Inhalte dieses Typs gefunden. Entfernen Sie den Bestätigungscode und starten Sie für eine andere Auswahl einen neuen Import.',
    copy: 'Kopieren',
    cleanupFailed:
      'Löschen der privaten Dateien nicht bestätigt. Die Sitzung läuft automatisch ab.',
    source: 'Quelle',
    domain: 'Von einer Website',
    site: 'Zugriff auf die Quellwebsite bestätigen',
    hint: 'Geben Sie eine öffentliche HTTPS-Website an. Erst nach der Prüfung lesen wir öffentliche WordPress-Beiträge und Seiten oder einen Feed. Eine neue Sitzung ersetzt die vorherige.',
    address: 'Website-Adresse',
    method: 'Prüfmethode',
    rights:
      'Ich darf diese Website und ihre Inhalte übertragen und darin enthaltene personenbezogene Daten verarbeiten.',
    request: 'Prüfcode anfordern',
    until: 'Gültig bis',
    dns: 'DNS-TXT-Eintrag',
    file: 'Textdatei',
    meta: 'HTML-Meta-Tag',
    wordpress: 'WordPress-Plugin',
    api: 'Einmaliger API-Code',
    dnsHint:
      'Erstellen Sie einen TXT-Eintrag mit dem folgenden Namen und Wert. Warten Sie auf die DNS-Aktualisierung.',
    fileHint:
      'Stellen Sie unter dieser Adresse eine Datei vom Typ text/plain bereit, die nur die folgende Zeile enthält.',
    metaHint: 'Fügen Sie dieses Tag im <head> der Startseite ein.',
    wordpressHint:
      'Laden Sie das Plugin nach wp-content/plugins, aktivieren Sie es und geben Sie den Code unter Einstellungen → MDHAPS ein.',
    apiHint:
      'Beantworten Sie GET-Anfragen an diese Adresse mit exakt dem folgenden JSON und dem Typ application/json.',
    remove:
      'Lassen Sie den Nachweis bis zum Ende des Einlesens bestehen. Entfernen Sie ihn bei Abbruch.',
    verify: 'Zugriff prüfen',
    verified: 'Bestätigt',
    scanHint:
      'Nur öffentliche Inhalte werden gelesen. Wählen Sie aus, was Sie privat prüfen möchten. Es werden noch keine Entwürfe erstellt.',
    limit: 'Maximale Anzahl (1–1.000)',
    path: 'Feed-Pfad ab Domain-Stamm',
    photo:
      'Ich stimme zu, Bilder zur Vorschau privat zu speichern. Bis zu 100 Bilder mit je 8 MiB und 25 MP, insgesamt 32 MiB.',
    scan: 'Vorschau vorbereiten',
    requests: 'Anfragen an die Quelle',
    cleanup:
      'Einlesen abgeschlossen. Entfernen Sie den DNS-Eintrag, die Datei, das Tag, das Plugin oder die API-Antwort von der Quellwebsite.',
    images: 'Private Bilder',
    exposure:
      'Nur ausgewählte Inhalte werden zu Entwürfen. Die verwendeten Bilder sind sofort über direkte Links zugänglich, auch vor der Veröffentlichung.',
    invalidSite:
      'Geben Sie eine öffentliche HTTPS-Adresse mit Port 443 ohne Zugangsdaten, Abfrageparameter oder Fragment ein. Prüfen Sie den Pfad.',
    proofFailed:
      'Zugriff nicht bestätigt. Prüfen Sie Ort und genauen Wert des Codes. Sie haben fünf Versuche.',
    expired: 'Die Sitzung ist abgelaufen oder wurde ersetzt. Starten Sie einen neuen Import.',
    unavailable:
      'Die öffentliche Quelle konnte nicht gelesen werden. Prüfen Sie Zugriff, Adresse und Feed-Pfad.',
    busy: 'Übertragung vorübergehend nicht möglich. Versuchen Sie es in Kürze erneut.',
    limited: 'Übertragungslimit erreicht. Reduzieren Sie die Anzahl der Inhalte oder Bilder.',
    invalidMedia: 'Bild nicht verfügbar oder ungültig. Prüfen Sie Format und Größe.',
  },
  es: {
    wpBatches: 'WordPress por lotes',
    wpType: 'Contenido de WordPress',
    wpBoth: 'Entradas y páginas',
    wpPosts: 'Entradas',
    wpPages: 'Páginas',
    wpTotal: 'Total en WordPress',
    wpIncluded: 'En la vista previa',
    wpSkipped: 'Omitidos',
    wpRemaining: 'Sin revisar',
    wpIncomplete:
      'Se alcanzó el límite de la vista previa. Para migrar todo el sitio, inicie una nueva transferencia con «WordPress por lotes». Si repite la vista previa, volverá al principio.',
    wpEmpty:
      'No se encontraron contenidos públicos del tipo seleccionado. Quite el código de verificación e inicie otra migración para cambiar la selección.',
    copy: 'Copiar',
    cleanupFailed:
      'No se pudo confirmar la eliminación de los archivos privados. La sesión caducará automáticamente.',
    source: 'Origen',
    domain: 'Desde un sitio',
    site: 'Verificar el control del sitio de origen',
    hint: 'Indica un sitio HTTPS público. Solo después de la verificación leeremos entradas y páginas públicas de WordPress o un canal. Una nueva sesión sustituye a la anterior.',
    address: 'Dirección del sitio',
    method: 'Método de verificación',
    rights:
      'Tengo autorización para migrar este sitio y sus contenidos y para tratar los datos personales que puedan incluir.',
    request: 'Obtener código de verificación',
    until: 'Válido hasta',
    dns: 'Registro TXT de DNS',
    file: 'Archivo de texto',
    meta: 'Etiqueta meta HTML',
    wordpress: 'Complemento de WordPress',
    api: 'Código de un solo uso para la API',
    dnsHint:
      'Crea un registro TXT con el nombre y el valor indicados. Espera a que se actualice el DNS.',
    fileHint:
      'Publica en esta dirección un archivo de tipo text/plain que contenga solo la línea siguiente.',
    metaHint: 'Inserta esta etiqueta en el <head> de la página de inicio.',
    wordpressHint:
      'Descarga el complemento en wp-content/plugins, actívalo e introduce el código en Ajustes → MDHAPS.',
    apiHint:
      'Configura esta dirección para que responda a GET con el JSON exacto que se indica abajo y el tipo application/json.',
    remove: 'Mantén la verificación hasta que finalice la lectura. Si cancelas, retírala.',
    verify: 'Verificar sitio',
    verified: 'Verificado',
    scanHint:
      'Solo se leen contenidos públicos. Elige qué revisar en privado. Todavía no se crearán borradores.',
    limit: 'Máximo de elementos (1–1000)',
    path: 'Ruta del canal desde la raíz del dominio',
    photo:
      'Autorizo copiar imágenes a un espacio privado para revisarlas. Hasta 100 imágenes de 8 MiB y 25 MP cada una, 32 MiB en total.',
    scan: 'Preparar vista previa',
    requests: 'Solicitudes al origen',
    cleanup:
      'Lectura finalizada. Elimina del sitio de origen el registro DNS, archivo, etiqueta, complemento o respuesta de la API.',
    images: 'Imágenes privadas',
    exposure:
      'Solo se crearán borradores de los contenidos seleccionados. Las imágenes utilizadas estarán disponibles por enlace directo de inmediato, incluso antes de publicar.',
    invalidSite:
      'Usa una dirección HTTPS pública en el puerto 443 sin credenciales, parámetros ni fragmentos. Comprueba la ruta.',
    proofFailed:
      'No se pudo verificar el sitio. Comprueba la ubicación y el valor exacto del código. Tienes cinco intentos.',
    expired: 'La sesión caducó o fue reemplazada. Inicia otra importación.',
    unavailable:
      'No se pudo leer el origen público. Comprueba el acceso, la dirección y la ruta del canal.',
    busy: 'Transferencia temporalmente no disponible. Inténtalo de nuevo en breve.',
    limited: 'Se alcanzó el límite de transferencia. Reduce el número de elementos o imágenes.',
    invalidMedia: 'Imagen no disponible o no válida. Revisa el formato y el tamaño.',
  },
  fr: {
    wpBatches: 'WordPress par lots',
    wpType: 'Contenus WordPress',
    wpBoth: 'Articles et pages',
    wpPosts: 'Articles',
    wpPages: 'Pages',
    wpTotal: 'Total dans WordPress',
    wpIncluded: 'Dans l’aperçu',
    wpSkipped: 'Ignorés',
    wpRemaining: 'Non vérifiés',
    wpIncomplete:
      'La limite de l’aperçu est atteinte. Pour tout le site, lancez un nouveau transfert avec « WordPress par lots ». Relancer l’aperçu reprend au début.',
    wpEmpty:
      'Aucun contenu public de ce type. Retirez le code de vérification et démarrez un nouveau transfert pour changer de sélection.',
    copy: 'Copier',
    cleanupFailed:
      'La suppression des fichiers privés n’a pas pu être confirmée. La session expirera automatiquement.',
    source: 'Source',
    domain: 'Depuis un site',
    site: 'Vérifier le contrôle du site source',
    hint: 'Indiquez un site HTTPS public. La lecture des articles et pages publics WordPress ou du flux aura lieu après vérification. Toute nouvelle session remplace la précédente.',
    address: 'Adresse du site',
    method: 'Méthode de vérification',
    rights:
      'Je suis autorisé à transférer ce site et son contenu et à traiter les données personnelles qu’ils peuvent contenir.',
    request: 'Obtenir le code',
    until: 'Valable jusqu’à',
    dns: 'Enregistrement DNS TXT',
    file: 'Fichier texte',
    meta: 'Balise meta HTML',
    wordpress: 'Extension WordPress',
    api: 'Code API à usage unique',
    dnsHint:
      'Créez un enregistrement TXT avec le nom et la valeur indiqués. Attendez la mise à jour du DNS.',
    fileHint:
      'Placez à cette adresse un fichier de type text/plain contenant uniquement la ligne ci-dessous.',
    metaHint: 'Insérez cette balise dans la section <head> de la page d’accueil.',
    wordpressHint:
      'Téléchargez l’extension dans wp-content/plugins, activez-la et saisissez le code dans Réglages → MDHAPS.',
    apiHint:
      'Configurez cette adresse pour répondre aux requêtes GET avec exactement le JSON suivant et le type application/json.',
    remove: 'Conservez la preuve jusqu’à la fin de la lecture. Supprimez-la en cas d’annulation.',
    verify: 'Vérifier le site',
    verified: 'Vérifié',
    scanHint:
      'Seuls les contenus publics sont lus. Choisissez les éléments à vérifier en privé. Aucun brouillon ne sera créé à cette étape.',
    limit: 'Nombre maximal (1 à 1 000)',
    path: 'Chemin du flux depuis la racine du domaine',
    photo:
      'J’accepte la copie des images dans un espace privé pour vérification. Jusqu’à 100 images de 8 Mio et 25 Mpx chacune, 32 Mio au total.',
    scan: 'Préparer l’aperçu',
    requests: 'Requêtes au site source',
    cleanup:
      'Lecture terminée. Supprimez du site source l’enregistrement DNS, le fichier, la balise, l’extension ou la réponse de l’API.',
    images: 'Images privées',
    exposure:
      'Seuls les éléments sélectionnés deviendront des brouillons. Les images utilisées seront immédiatement accessibles par lien direct, avant même la publication.',
    invalidSite:
      'Saisissez une adresse HTTPS publique sur le port 443 sans identifiants, paramètres ni fragment. Vérifiez le chemin.',
    proofFailed:
      'Échec de la vérification. Vérifiez l’emplacement et la valeur exacte du code. Vous avez droit à cinq essais.',
    expired: 'La session a expiré ou a été remplacée. Lancez un nouvel import.',
    unavailable:
      'Lecture impossible. Vérifiez l’accès public, l’adresse du site et le chemin du flux.',
    busy: 'Transfert temporairement indisponible. Réessayez dans un instant.',
    limited: 'Limite de transfert atteinte. Réduisez le nombre d’éléments ou d’images.',
    invalidMedia: 'Image indisponible ou non valide. Vérifiez son format et sa taille.',
  },
  pt: {
    wpBatches: 'WordPress em lotes',
    wpType: 'Conteúdo do WordPress',
    wpBoth: 'Posts e páginas',
    wpPosts: 'Posts',
    wpPages: 'Páginas',
    wpTotal: 'Total no WordPress',
    wpIncluded: 'Na prévia',
    wpSkipped: 'Ignorados',
    wpRemaining: 'Não verificados',
    wpIncomplete:
      'O limite da prévia foi atingido. Para migrar todo o site, inicie uma nova transferência com “WordPress em lotes”. Repetir a prévia volta ao início.',
    wpEmpty:
      'Nenhum conteúdo público desse tipo foi encontrado. Remova o código de verificação e inicie uma nova transferência para alterar a seleção.',
    copy: 'Copiar',
    cleanupFailed:
      'Não foi possível confirmar a remoção dos arquivos privados. A sessão expirará automaticamente.',
    source: 'Origem',
    domain: 'De um site',
    site: 'Confirmar o controle do site de origem',
    hint: 'Informe um site HTTPS público. Só após a verificação leremos páginas e posts públicos do WordPress ou um feed. Uma nova sessão substitui a anterior.',
    address: 'Endereço do site',
    method: 'Método de verificação',
    rights:
      'Tenho autorização para migrar este site e seu conteúdo e para tratar os dados pessoais que possam estar incluídos.',
    request: 'Obter código de verificação',
    until: 'Válido até',
    dns: 'Registro TXT no DNS',
    file: 'Arquivo de texto',
    meta: 'Meta tag HTML',
    wordpress: 'Plugin do WordPress',
    api: 'Código de uso único para a API',
    dnsHint: 'Crie um registro TXT com o nome e o valor abaixo. Aguarde a atualização do DNS.',
    fileHint:
      'Disponibilize neste endereço um arquivo do tipo text/plain contendo apenas a linha abaixo.',
    metaHint: 'Insira esta tag no <head> da página inicial.',
    wordpressHint:
      'Baixe o plugin em wp-content/plugins, ative-o e digite o código em Configurações → MDHAPS.',
    apiHint:
      'Configure este endereço para responder a GET com exatamente o JSON abaixo e o tipo application/json.',
    remove: 'Mantenha a verificação até o fim da leitura. Remova-a se cancelar.',
    verify: 'Verificar site',
    verified: 'Verificado',
    scanHint:
      'Apenas conteúdos públicos serão lidos. Escolha o que revisar em particular. Nenhum rascunho será criado ainda.',
    limit: 'Máximo de itens (1 a 1.000)',
    path: 'Caminho do feed a partir da raiz do domínio',
    photo:
      'Autorizo copiar imagens para um espaço privado de revisão. Até 100 imagens de 8 MiB e 25 MP cada, 32 MiB no total.',
    scan: 'Preparar prévia',
    requests: 'Solicitações à origem',
    cleanup:
      'Leitura concluída. Remova do site de origem o registro DNS, arquivo, tag, plugin ou resposta da API.',
    images: 'Imagens privadas',
    exposure:
      'Apenas os itens selecionados virarão rascunhos. As imagens usadas ficarão imediatamente disponíveis por link direto, mesmo antes da publicação.',
    invalidSite:
      'Informe um site HTTPS público na porta 443 sem credenciais, parâmetros ou fragmentos. Confira o caminho.',
    proofFailed:
      'Falha na verificação. Confira o local e o valor exato do código. Você tem cinco tentativas.',
    expired: 'A sessão expirou ou foi substituída. Inicie uma nova importação.',
    unavailable:
      'Não foi possível ler a origem pública. Confira o acesso, o endereço e o caminho do feed.',
    busy: 'Transferência temporariamente indisponível. Tente novamente em instantes.',
    limited: 'Limite de transferência atingido. Reduza o número de itens ou imagens.',
    invalidMedia: 'Imagem indisponível ou inválida. Confira o formato e o tamanho.',
  },
  zh: {
    wpBatches: '分批迁移 WordPress',
    wpType: 'WordPress 内容',
    wpBoth: '文章和页面',
    wpPosts: '文章',
    wpPages: '页面',
    wpTotal: 'WordPress 总数',
    wpIncluded: '已纳入预览',
    wpSkipped: '已跳过',
    wpRemaining: '尚未检查',
    wpIncomplete:
      '已达到预览上限。如需迁移整个站点，请使用“分批迁移 WordPress”开始新的迁移。重新预览会从第一项开始。',
    wpEmpty: '未找到所选类型的公开内容。请移除验证码并重新开始迁移，以更改选择。',
    copy: '复制',
    cleanupFailed: '无法确认私密文件已删除。会话将自动过期。',
    source: '来源',
    domain: '从网站导入',
    site: '验证对源网站的控制权',
    hint: '输入可公开访问的 HTTPS 网站。验证通过后，系统才会读取 WordPress 公开文章和页面或订阅源。新会话会替换上一次会话。',
    address: '网站地址',
    method: '验证方式',
    rights: '我有权迁移此网站及其内容，并处理其中可能包含的个人数据。',
    request: '获取验证码',
    until: '有效期至',
    dns: 'DNS TXT 记录',
    file: '文本文件',
    meta: 'HTML 元标签',
    wordpress: 'WordPress 插件',
    api: '一次性 API 验证码',
    dnsHint: '使用下方的名称和值创建 TXT 记录，等待 DNS 更新。',
    fileHint: '在此地址提供一个 text/plain 文件，内容仅为下方这一行。',
    metaHint: '将以下标签添加到首页的 <head> 中。',
    wordpressHint: '将插件下载到 wp-content/plugins，启用后在“设置 → MDHAPS”中输入验证码。',
    apiHint: '配置此地址，使 GET 请求返回与下方完全一致的 JSON，内容类型为 application/json。',
    remove: '请保留验证信息直到读取结束。如取消迁移，请移除验证信息。',
    verify: '验证网站',
    verified: '验证通过',
    scanHint: '仅读取公开内容。请选择要在私密预览中查看的内容。此步骤不会创建草稿。',
    limit: '最多条目数（1–1,000）',
    path: '从域名根目录开始的订阅源路径',
    photo:
      '我同意将图片复制到私密存储空间供预览。最多 100 张，每张不超过 8 MiB 和 2,500 万像素，总计不超过 32 MiB。',
    scan: '准备预览',
    requests: '向源站发出的请求数',
    cleanup: '读取完成。请从源站移除用于验证的 DNS 记录、文件、标签、插件或 API 响应。',
    images: '私密图片',
    exposure:
      '只有选中的内容会保存为草稿。草稿中使用的图片将立即可通过直接链接访问，即使尚未发布。',
    invalidSite:
      '请输入使用 443 端口的公开 HTTPS 地址，不含登录信息、查询参数或片段。请检查网站路径。',
    proofFailed: '网站验证失败。请检查验证码的位置和内容。最多可尝试五次。',
    expired: '会话已过期或已被替换。请重新开始导入。',
    unavailable: '无法读取公开内容。请检查访问权限、网站地址和订阅源路径。',
    busy: '暂时无法迁移。请稍后重试。',
    limited: '已达到迁移上限。请减少条目或图片数量后重试。',
    invalidMedia: '图片不可用或无效。请检查格式和大小。',
  },
  ja: {
    wpBatches: 'WordPress の分割移行',
    wpType: 'WordPress のコンテンツ',
    wpBoth: '投稿と固定ページ',
    wpPosts: '投稿',
    wpPages: '固定ページ',
    wpTotal: 'WordPress の合計',
    wpIncluded: 'プレビュー対象',
    wpSkipped: 'スキップ',
    wpRemaining: '未確認',
    wpIncomplete:
      'プレビュー件数の上限に達しました。サイト全体には「WordPress の分割移行」で新しい移行を開始してください。再びプレビューすると先頭から始まります。',
    wpEmpty:
      '選択した種類の公開コンテンツはありません。確認コードを削除し、新しい移行を開始して選択を変更してください。',
    copy: 'コピー',
    cleanupFailed: '非公開ファイルの削除を確認できません。セッションは自動的に終了します。',
    source: '移行元',
    domain: 'サイトから',
    site: '移行元サイトの管理権限を確認',
    hint: '公開 HTTPS サイトを指定してください。確認後にのみ、WordPress の公開投稿と固定ページ、またはフィードを読み取ります。新しいセッションを開始すると前回のセッションは無効になります。',
    address: 'サイトのアドレス',
    method: '確認方法',
    rights: 'このサイトとコンテンツを移行し、含まれる個人データを処理する権限があります。',
    request: '確認コードを取得',
    until: '有効期限',
    dns: 'DNS TXT レコード',
    file: 'テキストファイル',
    meta: 'HTML メタタグ',
    wordpress: 'WordPress プラグイン',
    api: '使い捨て API コード',
    dnsHint: '以下の名前と値で TXT レコードを作成し、DNS に反映されるまでお待ちください。',
    fileHint: '以下の 1 行だけを含む text/plain ファイルをこのアドレスに配置します。',
    metaHint: 'ホームページの <head> に次のタグを追加します。',
    wordpressHint:
      'プラグインを wp-content/plugins にダウンロードして有効化し、「設定 → MDHAPS」でコードを入力します。',
    apiHint:
      'この URL への GET リクエストに対し、以下の JSON をそのまま application/json で返すように設定します。',
    remove: '読み込みが終わるまで確認情報を残してください。キャンセル時は削除してください。',
    verify: 'サイトを確認',
    verified: '確認済み',
    scanHint:
      '公開コンテンツのみ読み取ります。非公開でプレビューする内容を選んでください。まだ下書きは作成されません。',
    limit: '最大件数（1～1,000）',
    path: 'ドメインのルートからのフィードパス',
    photo:
      'プレビューのための非公開領域への画像のコピーに同意します。最大 100 枚、各 8 MiB・2,500 万画素まで、合計 32 MiB までです。',
    scan: 'プレビューを準備',
    requests: '移行元へのリクエスト数',
    cleanup:
      '読み込みが完了しました。確認に使った DNS レコード、ファイル、タグ、プラグイン、または API の応答を移行元から削除してください。',
    images: '非公開の画像',
    exposure:
      '選択した項目だけが下書きになります。下書きで使われた画像は公開前でもすぐに直接リンクからアクセスできます。',
    invalidSite:
      '認証情報、クエリ、フラグメントを含まないポート 443 の公開 HTTPS アドレスを入力し、パスを確認してください。',
    proofFailed:
      'サイトを確認できませんでした。コードの配置場所と内容を確認してください。試行は 5 回までです。',
    expired:
      'セッションの有効期限が切れたか、新しいセッションに置き換わりました。もう一度移行を始めてください。',
    unavailable:
      '公開データを読み取れませんでした。アクセス権、アドレス、フィードのパスを確認してください。',
    busy: '一時的に移行できません。しばらくしてから再度お試しください。',
    limited: '移行の上限に達しました。項目または画像の数を減らしてください。',
    invalidMedia: '画像を読み込めません。形式とサイズを確認してください。',
  },
  ar: {
    wpBatches: 'ووردبريس على دفعات',
    wpType: 'محتوى ووردبريس',
    wpBoth: 'المقالات والصفحات',
    wpPosts: 'المقالات',
    wpPages: 'الصفحات',
    wpTotal: 'الإجمالي في ووردبريس',
    wpIncluded: 'في المعاينة',
    wpSkipped: 'تم تخطيها',
    wpRemaining: 'لم تُفحص بعد',
    wpIncomplete:
      'بلغت المعاينة الحد الأقصى. لنقل الموقع بأكمله ابدأ عملية نقل جديدة عبر «ووردبريس على دفعات». عند تكرار المعاينة ستبدأ من أول عنصر.',
    wpEmpty:
      'لم نعثر على محتوى عام من النوع المحدد. أزل رمز التحقق وابدأ عملية نقل جديدة لتغيير اختيارك.',
    copy: 'نسخ',
    cleanupFailed: 'تعذّر تأكيد حذف الملفات الخاصة. ستنتهي الجلسة تلقائيًا.',
    source: 'المصدر',
    domain: 'من موقع',
    site: 'إثبات التحكم في الموقع المصدر',
    hint: 'أدخل عنوان موقع عام يستخدم HTTPS. لن نقرأ مقالات وصفحات WordPress العامة أو الخلاصة إلا بعد التحقق. تحل الجلسة الجديدة محل السابقة.',
    address: 'عنوان الموقع',
    method: 'طريقة التحقق',
    rights: 'لدي إذن بنقل هذا الموقع ومحتواه ومعالجة أي بيانات شخصية قد يتضمنها النقل.',
    request: 'الحصول على رمز التحقق',
    until: 'صالح حتى',
    dns: 'سجل TXT في DNS',
    file: 'ملف نصي',
    meta: 'وسم meta في HTML',
    wordpress: 'إضافة WordPress',
    api: 'رمز API لمرة واحدة',
    dnsHint: 'أنشئ سجل TXT بالاسم والقيمة أدناه وانتظر تحديث DNS.',
    fileHint: 'ضع في هذا العنوان ملفًا من النوع text/plain يحتوي على السطر التالي فقط.',
    metaHint: 'أضف هذا الوسم داخل <head> في الصفحة الرئيسية.',
    wordpressHint:
      'نزّل الإضافة في wp-content/plugins وفعّلها ثم أدخل الرمز في «الإعدادات ← MDHAPS».',
    apiHint: 'اضبط هذا العنوان ليرد على طلب GET بنص JSON المطابق لما يلي وبالنوع application/json.',
    remove: 'أبقِ وسيلة الإثبات حتى اكتمال القراءة. أزلها إذا ألغيت النقل.',
    verify: 'التحقق من الموقع',
    verified: 'تم التحقق',
    scanHint: 'تُقرأ المواد العامة فقط. اختر ما تريد معاينته بشكل خاص. لن تُنشأ أي مسودات الآن.',
    limit: 'الحد الأقصى للمواد (1–1,000)',
    path: 'مسار الخلاصة من جذر النطاق',
    photo:
      'أوافق على نسخ الصور إلى مساحة خاصة للمعاينة. حتى 100 صورة بحد 8 ميبي بايت و25 ميغابكسل لكل صورة و32 ميبي بايت إجمالًا.',
    scan: 'إعداد المعاينة',
    requests: 'الطلبات إلى المصدر',
    cleanup:
      'اكتملت القراءة. أزل سجل DNS أو الملف أو الوسم أو الإضافة أو رد API المستخدم للتحقق من الموقع المصدر.',
    images: 'صور خاصة',
    exposure:
      'ستُنشأ مسودات للمواد المحددة فقط. ستكون الصور المستخدمة فيها متاحة فورًا عبر روابط مباشرة حتى قبل النشر.',
    invalidSite:
      'أدخل عنوان HTTPS عامًا على المنفذ 443 من دون بيانات دخول أو معلمات استعلام أو جزء بعد علامة #. راجع المسار.',
    proofFailed: 'تعذّر التحقق من الموقع. راجع مكان الرمز وقيمته بدقة. لديك خمس محاولات.',
    expired: 'انتهت الجلسة أو حلت جلسة جديدة محلها. ابدأ عملية استيراد جديدة.',
    unavailable: 'تعذّرت قراءة المصدر العام. تحقق من صلاحيات الوصول وعنوان الموقع ومسار الخلاصة.',
    busy: 'النقل غير متاح مؤقتًا. أعد المحاولة بعد قليل.',
    limited: 'بلغت حد النقل. قلّل عدد المواد أو الصور وأعد المحاولة.',
    invalidMedia: 'الصورة غير متاحة أو غير صالحة. تحقق من التنسيق والحجم.',
  },
  hi: {
    wpBatches: 'WordPress को भागों में लाएँ',
    wpType: 'WordPress सामग्री',
    wpBoth: 'पोस्ट और पेज',
    wpPosts: 'पोस्ट',
    wpPages: 'पेज',
    wpTotal: 'WordPress में कुल',
    wpIncluded: 'पूर्वावलोकन में',
    wpSkipped: 'छोड़े गए',
    wpRemaining: 'जाँच शेष',
    wpIncomplete:
      'पूर्वावलोकन की सीमा पूरी हो गई है। पूरी साइट के लिए “WordPress को भागों में लाएँ” से नया स्थानांतरण शुरू करें। पूर्वावलोकन दोबारा चलाने पर शुरुआत से जाँच होगी।',
    wpEmpty:
      'चुने गए प्रकार की कोई सार्वजनिक सामग्री नहीं मिली। चयन बदलने के लिए पुष्टि कोड हटाएँ और नया स्थानांतरण शुरू करें।',
    copy: 'कॉपी करें',
    cleanupFailed: 'निजी फ़ाइलें हटने की पुष्टि नहीं हो सकी। सत्र अपने आप समाप्त हो जाएगा।',
    source: 'स्रोत',
    domain: 'वेबसाइट से',
    site: 'स्रोत वेबसाइट तक पहुँच की पुष्टि करें',
    hint: 'सार्वजनिक HTTPS वेबसाइट का पता दें। पुष्टि के बाद ही WordPress की सार्वजनिक पोस्ट और पेज या फ़ीड पढ़े जाएँगे। नया सत्र पिछले सत्र की जगह लेगा।',
    address: 'वेबसाइट का पता',
    method: 'पुष्टि का तरीका',
    rights:
      'मुझे यह वेबसाइट और इसकी सामग्री स्थानांतरित करने और इसमें शामिल व्यक्तिगत डेटा को संसाधित करने की अनुमति है।',
    request: 'पुष्टि कोड पाएँ',
    until: 'वैधता की सीमा',
    dns: 'DNS में TXT रिकॉर्ड',
    file: 'टेक्स्ट फ़ाइल',
    meta: 'HTML मेटा टैग',
    wordpress: 'WordPress प्लगइन',
    api: 'एक बार इस्तेमाल होने वाला API कोड',
    dnsHint: 'नीचे दिए गए नाम और मान से TXT रिकॉर्ड बनाएँ और DNS अपडेट होने तक प्रतीक्षा करें।',
    fileHint: 'इस पते पर text/plain फ़ाइल रखें जिसमें केवल नीचे दी गई पंक्ति हो।',
    metaHint: 'होम पेज के <head> में यह टैग जोड़ें।',
    wordpressHint:
      'प्लगइन को wp-content/plugins में डाउनलोड करके सक्रिय करें और सेटिंग्स → MDHAPS में कोड दर्ज करें।',
    apiHint:
      'इस पते पर GET अनुरोध का जवाब application/json प्रकार में ठीक नीचे दिए गए JSON के रूप में दें।',
    remove: 'पढ़ने का काम पूरा होने तक पुष्टि का साधन बनाए रखें। रद्द करने पर इसे हटा दें।',
    verify: 'वेबसाइट की पुष्टि करें',
    verified: 'पुष्टि हुई',
    scanHint:
      'केवल सार्वजनिक सामग्री पढ़ी जाएगी। निजी पूर्वावलोकन के लिए सामग्री चुनें। अभी ड्राफ़्ट नहीं बनेंगे।',
    limit: 'अधिकतम संख्या (1–1,000)',
    path: 'डोमेन के मूल से फ़ीड का पथ',
    photo:
      'मैं निजी पूर्वावलोकन के लिए चित्रों की प्रतिलिपि बनाने की अनुमति देता हूँ। अधिकतम 100 चित्र, प्रत्येक 8 MiB और 25 मेगापिक्सेल तक, कुल 32 MiB तक।',
    scan: 'पूर्वावलोकन तैयार करें',
    requests: 'स्रोत को भेजे गए अनुरोध',
    cleanup:
      'पढ़ने का काम पूरा हुआ। स्रोत वेबसाइट से पुष्टि के लिए इस्तेमाल किया गया DNS रिकॉर्ड, फ़ाइल, टैग, प्लगइन या API जवाब हटा दें।',
    images: 'निजी चित्र',
    exposure:
      'केवल चुनी हुई सामग्री के ड्राफ़्ट बनेंगे। उनमें इस्तेमाल किए गए चित्र प्रकाशन से पहले ही सीधे लिंक से तुरंत उपलब्ध हो जाएँगे।',
    invalidSite:
      'पोर्ट 443 पर सार्वजनिक HTTPS पता दें। लॉगिन विवरण, क्वेरी पैरामीटर और फ़्रैगमेंट न जोड़ें। पथ जाँचें।',
    proofFailed:
      'वेबसाइट की पुष्टि नहीं हुई। कोड का स्थान और मान जाँचें। आप पाँच बार कोशिश कर सकते हैं।',
    expired: 'सत्र समाप्त हो गया या नया सत्र शुरू हो गया। आयात फिर से शुरू करें।',
    unavailable: 'सार्वजनिक सामग्री पढ़ी नहीं जा सकी। पहुँच, वेबसाइट का पता और फ़ीड पथ जाँचें।',
    busy: 'अभी स्थानांतरण उपलब्ध नहीं है। थोड़ी देर में फिर कोशिश करें।',
    limited: 'स्थानांतरण सीमा पूरी हुई। सामग्री या चित्रों की संख्या घटाकर फिर कोशिश करें।',
    invalidMedia: 'चित्र उपलब्ध नहीं है या अमान्य है। प्रारूप और आकार जाँचें।',
  },
} satisfies Record<LocaleCode, Record<string, string>>;
