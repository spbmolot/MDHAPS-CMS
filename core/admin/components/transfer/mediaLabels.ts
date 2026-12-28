import type { LocaleCode } from '@/lib/i18n';

export const mediaLabels = {
  en: {
    title: 'Image links matched',
    help: 'Choose the WordPress export folder containing media-map.json and media/. Only images referenced in this file are checked. Up to 1,000 links.',
    choose: 'Choose export folder',
    checking: 'Checking local images',
    uploading: 'Linking images',
    linked: 'Linked to the media library',
    consent:
      'Add missing images to the shared media library. They will remain there even if I cancel the import.',
    apply: 'Link images',
    missing: 'No matching images in this folder.',
    invalid:
      'Check media-map.json and the images. A file may be missing, changed or larger than 8 MiB.',
    failed: 'Could not link all images. Progress is saved. Retry to continue.',
    secure: 'Open the admin panel over HTTPS or localhost to verify the files.',
  },
  ru: {
    title: 'Распознано ссылок на изображения',
    help: 'Выберите папку выгрузки WordPress с файлом media-map.json и каталогом media/. Проверим только изображения из текущей части. В карте может быть до 1 000 ссылок.',
    choose: 'Выбрать папку выгрузки',
    checking: 'Проверяем файлы на компьютере',
    uploading: 'Связываем изображения с материалами',
    linked: 'Связано с медиатекой',
    consent:
      'Добавить недостающие изображения в общую медиатеку. Они останутся там, даже если я отменю импорт.',
    apply: 'Связать изображения',
    missing: 'В этой папке нет изображений для текущей части.',
    invalid:
      'Проверьте media-map.json и изображения. Возможно, файла нет в папке, он изменён или занимает больше 8 МиБ.',
    failed:
      'Не все изображения удалось связать. Уже готовые сохранены. Повторите попытку, чтобы продолжить.',
    secure: 'Для проверки файлов откройте админку через HTTPS или localhost.',
  },
  de: {
    title: 'Erkannte Bildlinks',
    help: 'Wählen Sie den WordPress-Exportordner mit media-map.json und media/. Nur Bilder aus dieser Datei werden geprüft. Bis zu 1.000 Links.',
    choose: 'Exportordner wählen',
    checking: 'Lokale Bilder werden geprüft',
    uploading: 'Bilder werden verknüpft',
    linked: 'Mit der Mediathek verknüpft',
    consent:
      'Fehlende Bilder zur gemeinsamen Mediathek hinzufügen. Sie bleiben dort, auch wenn ich den Import abbreche.',
    apply: 'Bilder verknüpfen',
    missing: 'In diesem Ordner gibt es keine passenden Bilder.',
    invalid:
      'Prüfen Sie media-map.json und die Bilder. Eine Datei fehlt, wurde geändert oder ist größer als 8 MiB.',
    failed:
      'Einige Bilder konnten nicht verknüpft werden. Der Fortschritt wurde gespeichert. Versuchen Sie es erneut.',
    secure: 'Öffnen Sie die Verwaltung über HTTPS oder localhost, um die Dateien zu prüfen.',
  },
  es: {
    title: 'Enlaces de imagen reconocidos',
    help: 'Elige la carpeta de exportación de WordPress con media-map.json y media/. Solo se comprueban las imágenes de este archivo. Hasta 1000 enlaces.',
    choose: 'Elegir carpeta de exportación',
    checking: 'Comprobando imágenes locales',
    uploading: 'Vinculando imágenes',
    linked: 'Enlaces a la biblioteca multimedia',
    consent:
      'Añadir las imágenes que faltan a la biblioteca compartida. Permanecerán allí aunque cancele la importación.',
    apply: 'Vincular imágenes',
    missing: 'Esta carpeta no contiene imágenes que coincidan.',
    invalid:
      'Revisa media-map.json y las imágenes. Es posible que falte un archivo, se haya modificado o supere los 8 MiB.',
    failed:
      'No se pudieron vincular todas las imágenes. Se guardó el progreso. Vuelve a intentarlo.',
    secure:
      'Abre el panel de administración mediante HTTPS o localhost para comprobar los archivos.',
  },
  fr: {
    title: 'Liens d’images reconnus',
    help: 'Sélectionnez le dossier d’export WordPress contenant media-map.json et media/. Seules les images de ce fichier sont vérifiées. Jusqu’à 1 000 liens.',
    choose: 'Choisir le dossier d’export',
    checking: 'Vérification des images locales',
    uploading: 'Association des images',
    linked: 'Liens vers la médiathèque',
    consent:
      'Ajouter les images manquantes à la médiathèque partagée. Elles y resteront même si j’annule l’import.',
    apply: 'Associer les images',
    missing: 'Aucune image correspondante dans ce dossier.',
    invalid:
      'Vérifiez media-map.json et les images. Un fichier peut être absent, modifié ou dépasser 8 Mio.',
    failed:
      'Certaines images n’ont pas pu être associées. La progression est enregistrée. Réessayez pour continuer.',
    secure: 'Ouvrez le panneau d’administration via HTTPS ou localhost pour vérifier les fichiers.',
  },
  pt: {
    title: 'Links de imagens reconhecidos',
    help: 'Escolha a pasta de exportação do WordPress com media-map.json e media/. Só verificamos as imagens deste arquivo. Até 1.000 links.',
    choose: 'Escolher pasta de exportação',
    checking: 'Verificando imagens locais',
    uploading: 'Vinculando imagens',
    linked: 'Links para a biblioteca de mídia',
    consent:
      'Adicionar as imagens que faltam à biblioteca de mídia compartilhada. Elas ficarão lá mesmo se eu cancelar a importação.',
    apply: 'Vincular imagens',
    missing: 'Nenhuma imagem correspondente nesta pasta.',
    invalid:
      'Verifique media-map.json e as imagens. Um arquivo pode estar ausente, ter sido alterado ou ultrapassar 8 MiB.',
    failed:
      'Não foi possível vincular todas as imagens. O progresso foi salvo. Tente novamente para continuar.',
    secure: 'Abra o painel de administração por HTTPS ou localhost para verificar os arquivos.',
  },
  zh: {
    title: '已识别的图片链接',
    help: '选择包含 media-map.json 和 media/ 的 WordPress 导出文件夹。只检查当前文件引用的图片。最多支持 1,000 个链接。',
    choose: '选择导出文件夹',
    checking: '正在检查本地图片',
    uploading: '正在关联图片',
    linked: '已关联到媒体库',
    consent: '将缺少的图片添加到共享媒体库。即使取消导入，图片也会保留在媒体库中。',
    apply: '关联图片',
    missing: '该文件夹中没有匹配的图片。',
    invalid: '请检查 media-map.json 和图片。文件可能缺失、已更改或超过 8 MiB。',
    failed: '部分图片未能关联。进度已保存，请重试以继续。',
    secure: '请通过 HTTPS 或 localhost 打开管理面板以验证文件。',
  },
  ja: {
    title: '認識した画像リンク',
    help: 'media-map.json と media/ を含む WordPress のエクスポートフォルダーを選択してください。このファイルで参照されている画像のみを確認します。リンクは最大 1,000 件です。',
    choose: 'エクスポートフォルダーを選択',
    checking: 'ローカル画像を確認中',
    uploading: '画像を関連付けています',
    linked: 'メディアライブラリに関連付け済み',
    consent:
      '不足している画像を共有メディアライブラリに追加します。インポートを取り消しても画像は残ります。',
    apply: '画像を関連付ける',
    missing: 'このフォルダーに一致する画像はありません。',
    invalid:
      'media-map.json と画像を確認してください。ファイルが見つからない、変更されている、または 8 MiB を超えている可能性があります。',
    failed:
      '一部の画像を関連付けられませんでした。進行状況は保存されています。もう一度お試しください。',
    secure: 'ファイルを確認するには、HTTPS または localhost で管理画面を開いてください。',
  },
  ar: {
    title: 'روابط الصور التي تم التعرف عليها',
    help: 'اختر مجلد تصدير ووردبريس الذي يحتوي على media-map.json ومجلد media/. نفحص صور هذا الملف فقط. الحد الأقصى ١٠٠٠ رابط.',
    choose: 'اختيار مجلد التصدير',
    checking: 'جارٍ فحص الصور المحلية',
    uploading: 'جارٍ ربط الصور',
    linked: 'الروابط بمكتبة الوسائط',
    consent:
      'أوافق على إضافة الصور الناقصة إلى مكتبة الوسائط المشتركة. ستبقى الصور فيها حتى لو ألغيت الاستيراد.',
    apply: 'ربط الصور',
    missing: 'لا توجد صور مطابقة في هذا المجلد.',
    invalid:
      'تحقق من ملف media-map.json والصور. قد يكون أحد الملفات مفقودًا أو معدّلًا أو أكبر من ٨ ميبيبايت.',
    failed: 'تعذّر ربط بعض الصور. تم حفظ التقدم. أعد المحاولة للمتابعة.',
    secure: 'افتح لوحة الإدارة عبر HTTPS أو localhost للتحقق من الملفات.',
  },
  hi: {
    title: 'पहचाने गए चित्र लिंक',
    help: 'WordPress का वह निर्यात फ़ोल्डर चुनें जिसमें media-map.json और media/ हों। इस फ़ाइल में दिए गए चित्रों की ही जाँच होगी। अधिकतम 1,000 लिंक।',
    choose: 'निर्यात फ़ोल्डर चुनें',
    checking: 'स्थानीय चित्रों की जाँच हो रही है',
    uploading: 'चित्र जोड़े जा रहे हैं',
    linked: 'मीडिया लाइब्रेरी से जुड़े लिंक',
    consent:
      'जो चित्र साझा मीडिया लाइब्रेरी में नहीं हैं, उन्हें जोड़ें। आयात रद्द करने पर भी वे वहाँ रहेंगे।',
    apply: 'चित्र जोड़ें',
    missing: 'इस फ़ोल्डर में कोई मेल खाता चित्र नहीं है।',
    invalid:
      'media-map.json और चित्रों की जाँच करें। कोई फ़ाइल गायब हो सकती है, बदल गई है या 8 MiB से बड़ी है।',
    failed:
      'कुछ चित्र नहीं जोड़े जा सके। प्रगति सहेज ली गई है। जारी रखने के लिए फिर से कोशिश करें।',
    secure: 'फ़ाइलों की जाँच के लिए HTTPS या localhost से एडमिन पैनल खोलें।',
  },
} satisfies Record<LocaleCode, Record<string, string>>;
