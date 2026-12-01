import i18n from "i18next";
import { initReactI18next } from "react-i18next";

// Kyrgyz UI strings are a draft — to be reviewed by the language consultant.
const ru = {
  app: { name: "Süylö", tagline: "Тренажёр произношения и грамматики кыргызского языка" },
  nav: { home: "Главная", sets: "Наборы", profile: "Профиль", admin: "Админ", logout: "Выйти", login: "Войти" },
  auth: {
    login: "Вход", register: "Регистрация", email: "E-mail", password: "Пароль", submit: "Войти",
    createAccount: "Создать аккаунт", haveAccount: "Уже есть аккаунт?", noAccount: "Нет аккаунта?",
    uiLanguage: "Язык интерфейса",
    consentVoice: "Я согласен(на) на запись и хранение моего голоса для проверки произношения. Записи можно удалить в профиле.",
    consentResearch: "Разрешаю использовать мои записи в обезличенном виде для исследования (необязательно).",
    passwordHint: "Не менее 8 символов",
  },
  home: {
    speak: "Говорить", speakDesc: "Прочитайте фразу вслух — система покажет, какие звуки получились",
    write: "Писать", writeDesc: "Переведите или допишите предложение — система найдёт ошибки и объяснит их",
    frequent: "Ваши частые ошибки", noErrors: "Пока ошибок нет — начните с любого упражнения.",
    train: "Тренировать", times: "{{count}} раз",
  },
  sets: { title: "Наборы фраз", speaking: "Говорить", writing: "Писать", progress: "{{done}} из {{total}}", open: "Открыть", empty: "Наборов пока нет" },
  speak: {
    listen: "Эталон", record: "Записать", stop: "Остановить", sending: "Проверяем…", again: "Ещё раз", next: "Дальше",
    tapLetter: "Нажмите на красную или жёлтую букву, чтобы увидеть подсказку.",
    score: "Оценка", correct: "хорошо", uncertain: "неуверенно", error: "ошибка",
    micDenied: "Доступ к микрофону запрещён. Разрешите его в настройках браузера и обновите страницу.",
    micMissing: "Микрофон не найден.",
    insecure: "Запись голоса работает только по HTTPS.",
    unsupported: "Браузер не поддерживает запись звука.",
    autoStop: "Запись остановится автоматически через 10 с",
    wrongPhrase: "Похоже, была сказана другая фраза. Прочитайте фразу на экране.",
    noConsent: "Записи не сохраняются: вы не дали согласие на хранение голоса.",
    recognized: "Распознано",
  },
  write: {
    placeholder: "Введите ответ на кыргызском…", check: "Проверить", checking: "Проверяем…",
    noErrors: "Ошибок не найдено!", corrected: "Исправленный вариант", reference: "Эталонный ответ",
    tapError: "Нажмите на подчёркнутое слово, чтобы увидеть объяснение.", mode: "Режим проверки",
    modes: { hybrid: "Гибрид", rules: "Правила", neural: "Нейросеть" },
    sourceRules: "правило", sourceNeural: "нейросеть",
  },
  profile: {
    title: "Профиль", stats: "Статистика", attempts: "Попыток", speaking: "Произношение", writing: "Письмо",
    avgScore: "Средняя оценка произношения", topErrors: "Частые ошибки", history: "История попыток",
    delete: "Удалить мои записи и данные", deleteAccount: "Удалить аккаунт полностью",
    deleteConfirm: "Удалить все попытки и записи голоса? Действие необратимо.",
    deleted: "Удалено попыток: {{count}}", consent: "Хранить записи голоса", language: "Язык интерфейса",
    empty: "Попыток пока нет", loadMore: "Показать ещё",
  },
  train: { title: "Тренировка по вашим ошибкам", empty: "Нет подходящих упражнений" },
  admin: {
    title: "Администрирование", sets: "Наборы фраз", stats: "Статистика", keys: "API-ключи",
    newSet: "Новый набор", newPhrase: "Новая фраза", title_: "Название", type: "Тип", level: "Уровень",
    description: "Описание", text: "Текст (кыргызский)", translation: "Перевод", prompt: "Задание",
    targetSounds: "Трудные звуки (через запятую)", targetGrammar: "Грамматика (через запятую)",
    save: "Сохранить", cancel: "Отмена", delete: "Удалить", edit: "Изменить", upload: "Загрузить аудио",
    confirmDelete: "Удалить?", users: "Пользователей", latency: "Задержка (p50 / p95)",
    hardest: "Самые трудные фразы", owner: "Владелец", rateLimit: "Лимит, запросов/мин", create: "Создать",
    keyOnce: "Скопируйте ключ — он показывается один раз:", revoke: "Отозвать", active: "активен", revoked: "отозван",
  },
  errors: { generic: "Что-то пошло не так", network: "Нет соединения с сервером", notFound: "Страница не найдена" },
  common: { loading: "Загрузка…", back: "Назад" },
};

const ky: typeof ru = {
  app: { name: "Süylö", tagline: "Кыргыз тилинин айтылышы жана грамматикасы боюнча машыктыргыч" },
  nav: { home: "Башкы бет", sets: "Топтомдор", profile: "Профиль", admin: "Админ", logout: "Чыгуу", login: "Кирүү" },
  auth: {
    login: "Кирүү", register: "Катталуу", email: "E-mail", password: "Сырсөз", submit: "Кирүү",
    createAccount: "Аккаунт түзүү", haveAccount: "Аккаунтуңуз барбы?", noAccount: "Аккаунтуңуз жокпу?",
    uiLanguage: "Интерфейстин тили",
    consentVoice: "Айтылышты текшерүү үчүн үнүмдү жаздырууга жана сактоого макулмун. Жазууларды профилден өчүрсө болот.",
    consentResearch: "Жазууларымды аты-жөнсүз изилдөө үчүн колдонууга уруксат берем (милдеттүү эмес).",
    passwordHint: "Кеминде 8 белги",
  },
  home: {
    speak: "Сүйлөө", speakDesc: "Фразаны үн чыгарып окуңуз — кайсы үндөр туура чыкканын көрөсүз",
    write: "Жазуу", writeDesc: "Сүйлөмдү которуңуз же толуктаңыз — система каталарды таап, түшүндүрөт",
    frequent: "Көп кездешкен каталарыңыз", noErrors: "Азырынча ката жок — каалаган көнүгүүдөн баштаңыз.",
    train: "Машыгуу", times: "{{count}} жолу",
  },
  sets: { title: "Фразалар топтому", speaking: "Сүйлөө", writing: "Жазуу", progress: "{{total}} ичинен {{done}}", open: "Ачуу", empty: "Топтомдор азырынча жок" },
  speak: {
    listen: "Үлгү", record: "Жаздыруу", stop: "Токтотуу", sending: "Текшерилүүдө…", again: "Дагы бир жолу", next: "Кийинки",
    tapLetter: "Кеңешти көрүү үчүн кызыл же сары тамганы басыңыз.",
    score: "Баа", correct: "жакшы", uncertain: "так эмес", error: "ката",
    micDenied: "Микрофонго уруксат жок. Браузердин жөндөөлөрүнөн уруксат берип, баракты жаңылаңыз.",
    micMissing: "Микрофон табылган жок.",
    insecure: "Үн жаздыруу HTTPS аркылуу гана иштейт.",
    unsupported: "Браузер үн жаздырууну колдобойт.",
    autoStop: "Жаздыруу 10 секунддан кийин өзү токтойт",
    wrongPhrase: "Башка фраза айтылган окшойт. Экрандагы фразаны окуңуз.",
    noConsent: "Жазуулар сакталбайт: үндү сактоого макулдук берилген жок.",
    recognized: "Таанылганы",
  },
  write: {
    placeholder: "Жоопту кыргызча жазыңыз…", check: "Текшерүү", checking: "Текшерилүүдө…",
    noErrors: "Ката табылган жок!", corrected: "Оңдолгон варианты", reference: "Үлгү жооп",
    tapError: "Түшүндүрмөнү көрүү үчүн астын сызылган сөздү басыңыз.", mode: "Текшерүү режими",
    modes: { hybrid: "Гибрид", rules: "Эрежелер", neural: "Нейрон тармак" },
    sourceRules: "эреже", sourceNeural: "нейрон тармак",
  },
  profile: {
    title: "Профиль", stats: "Статистика", attempts: "Аракеттер", speaking: "Айтылыш", writing: "Жазуу",
    avgScore: "Айтылыштын орточо баасы", topErrors: "Көп кездешкен каталар", history: "Аракеттердин тарыхы",
    delete: "Жазууларымды жана маалыматтарымды өчүрүү", deleteAccount: "Аккаунтту толук өчүрүү",
    deleteConfirm: "Бардык аракеттер жана үн жазуулары өчүрүлсүнбү? Аны кайтаруу мүмкүн эмес.",
    deleted: "Өчүрүлгөн аракеттер: {{count}}", consent: "Үн жазууларын сактоо", language: "Интерфейстин тили",
    empty: "Аракеттер азырынча жок", loadMore: "Дагы көрсөтүү",
  },
  train: { title: "Каталарыңыз боюнча машыгуу", empty: "Ылайыктуу көнүгүү жок" },
  admin: {
    title: "Башкаруу", sets: "Фразалар топтому", stats: "Статистика", keys: "API ачкычтар",
    newSet: "Жаңы топтом", newPhrase: "Жаңы фраза", title_: "Аталышы", type: "Түрү", level: "Деңгээл",
    description: "Сүрөттөмө", text: "Текст (кыргызча)", translation: "Котормо", prompt: "Тапшырма",
    targetSounds: "Татаал үндөр (үтүр менен)", targetGrammar: "Грамматика (үтүр менен)",
    save: "Сактоо", cancel: "Жокко чыгаруу", delete: "Өчүрүү", edit: "Өзгөртүү", upload: "Аудио жүктөө",
    confirmDelete: "Өчүрүлсүнбү?", users: "Колдонуучулар", latency: "Кечигүү (p50 / p95)",
    hardest: "Эң татаал фразалар", owner: "Ээси", rateLimit: "Чек, суроо/мүн", create: "Түзүү",
    keyOnce: "Ачкычты көчүрүп алыңыз — ал бир гана жолу көрсөтүлөт:", revoke: "Жокко чыгаруу", active: "активдүү", revoked: "жокко чыгарылган",
  },
  errors: { generic: "Бир нерсе туура эмес болду", network: "Сервер менен байланыш жок", notFound: "Барак табылган жок" },
  common: { loading: "Жүктөлүүдө…", back: "Артка" },
};

function initialLang(): string {
  try {
    return localStorage.getItem("suylo_lang") ?? "ru";
  } catch {
    return "ru";
  }
}

void i18n.use(initReactI18next).init({
  resources: { ru: { translation: ru }, ky: { translation: ky } },
  lng: initialLang(),
  fallbackLng: "ru",
  interpolation: { escapeValue: false },
});

i18n.on("languageChanged", (lng) => {
  try {
    localStorage.setItem("suylo_lang", lng);
  } catch {
    /* ignore */
  }
  document.documentElement.lang = lng;
});

export default i18n;
