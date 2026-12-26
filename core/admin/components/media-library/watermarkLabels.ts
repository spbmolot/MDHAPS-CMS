import type { LocaleCode } from '@/lib/i18n';

export const watermarkLabels = {
  en: {
    title: 'Watermark',
    size: 'Use a photo up to 24 MP, at least 64 px per side, with room for a legible watermark.',
    shorter: 'The watermark does not fit. Shorten the text.',
    limit: 'The copy exceeds 10 MiB. Choose a smaller photo.',
    invalid: 'Use letters, numbers or symbols without control characters.',
  },
  ru: {
    title: 'Водяной знак',
    size: 'Выберите фото до 24 Мп со сторонами от 64 пикселей, на котором поместится подпись.',
    shorter: 'Подпись не помещается. Сократите текст.',
    limit: 'Копия больше 10 МиБ. Выберите фото поменьше.',
    invalid: 'Введите буквы, цифры или символы без управляющих знаков.',
  },
  ar: {
    title: 'علامة مائية',
    size: 'اختر صورة حتى 24 ميغابكسل، لا يقل طول أي ضلع فيها عن 64 بكسل، وتتسع لعلامة مائية مقروءة.',
    shorter: 'لا توجد مساحة كافية للعلامة المائية. اختصر النص.',
    limit: 'حجم النسخة يتجاوز 10 ميبيبايت. اختر صورة أصغر.',
    invalid: 'استخدم أحرفًا أو أرقامًا أو رموزًا دون محارف تحكم.',
  },
  de: {
    title: 'Wasserzeichen',
    size: 'Wählen Sie ein Foto bis 24 MP mit mindestens 64 Pixeln pro Seite und Platz für ein lesbares Wasserzeichen.',
    shorter: 'Das Wasserzeichen passt nicht. Kürzen Sie den Text.',
    limit: 'Die Kopie ist größer als 10 MiB. Wählen Sie ein kleineres Foto.',
    invalid: 'Verwenden Sie Buchstaben, Ziffern oder Symbole ohne Steuerzeichen.',
  },
  es: {
    title: 'Marca de agua',
    size: 'Elige una foto de hasta 24 MP con al menos 64 píxeles por lado y espacio para una marca de agua legible.',
    shorter: 'La marca de agua no cabe. Acorta el texto.',
    limit: 'La copia supera los 10 MiB. Elige una foto más pequeña.',
    invalid: 'Usa letras, números o símbolos sin caracteres de control.',
  },
  fr: {
    title: 'Filigrane',
    size: 'Choisissez une photo de 24 Mpx maximum avec au moins 64 pixels par côté et assez de place pour un filigrane lisible.',
    shorter: 'Le filigrane ne tient pas dans l’image. Raccourcissez le texte.',
    limit: 'La copie dépasse 10 Mio. Choisissez une photo plus petite.',
    invalid: 'Utilisez des lettres, des chiffres ou des symboles sans caractères de contrôle.',
  },
  hi: {
    title: 'वॉटरमार्क',
    size: '24 मेगापिक्सल तक की ऐसी फ़ोटो चुनें जिसकी हर भुजा कम से कम 64 पिक्सल हो और जिसमें वॉटरमार्क साफ़ दिख सके।',
    shorter: 'वॉटरमार्क के लिए जगह कम है। टेक्स्ट छोटा करें।',
    limit: 'कॉपी का आकार 10 MiB से ज़्यादा है। छोटी फ़ोटो चुनें।',
    invalid: 'अक्षर, अंक या प्रतीक लिखें। नियंत्रण वर्ण हटा दें।',
  },
  ja: {
    title: '透かし',
    size: '各辺が64ピクセル以上、最大2400万画素で、読みやすい透かしを入れる余白のある写真を選んでください。',
    shorter: '透かしが収まりません。文字数を減らしてください。',
    limit: 'コピーが10 MiBを超えています。小さい写真を選んでください。',
    invalid: '制御文字を含まない文字、数字、記号を入力してください。',
  },
  pt: {
    title: 'Marca d’água',
    size: 'Escolha uma foto de até 24 MP, com pelo menos 64 pixels por lado e espaço para uma marca d’água legível.',
    shorter: 'A marca d’água não cabe. Encurte o texto.',
    limit: 'A cópia ultrapassa 10 MiB. Escolha uma foto menor.',
    invalid: 'Use letras, números ou símbolos sem caracteres de controle.',
  },
  zh: {
    title: '水印',
    size: '请选择不超过 2400 万像素且每边至少 64 像素的照片，并确保有足够的空间清晰显示水印。',
    shorter: '水印放不下，请缩短文字。',
    limit: '副本超过 10 MiB，请选择较小的照片。',
    invalid: '请输入字母、数字或符号，请勿使用控制字符。',
  },
} satisfies Record<LocaleCode, Record<'title' | 'size' | 'shorter' | 'limit' | 'invalid', string>>;
