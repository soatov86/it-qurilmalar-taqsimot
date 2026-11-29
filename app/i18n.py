"""Ko'p tillilik (UZ / RU / EN).

Kalit — o'zbekcha matnning o'zi. Shablonlarda: {{ _("Xodimlar") }}.
Tarjima topilmasa o'zbekcha matn qaytadi (hech narsa buzilmaydi).

Dinamik xabarlar uchun {0}, {1} ko'rinishidagi shablon kalitlar ham bor:
  "Login '{0}' allaqachon mavjud"  ->  "Логин '{0}' уже существует"
Bunday kalitlar server xabarini (masalan, flash msg) tarjima qilishda
regex orqali moslanadi.
"""
import re

LANGS = {
    "uz": "O'zbekcha",
    "ru": "Русский",
    "en": "English",
}
DEFAULT_LANG = "uz"
LANG_COOKIE = "lang"

# "o'zbekcha": ("русский", "english")
_T = {
    # ---------- Umumiy / navigatsiya ----------
    "IT Qurilmalar Taqsimot Tizimi": ("Система распределения IT-устройств", "IT Equipment Distribution System"),
    "IT Qurilmalar": ("IT-устройства", "IT Equipment"),
    "Taqsimot tizimi": ("Система распределения", "Distribution system"),
    "Asosiy": ("Основное", "Main"),
    "Taqsimot": ("Распределение", "Distribution"),
    "Boshqaruv": ("Управление", "Administration"),
    "Bosh sahifa": ("Главная", "Dashboard"),
    "Xodimlar": ("Сотрудники", "Employees"),
    "Qurilmalar": ("Устройства", "Devices"),
    "Qurilmalar statusi": ("Статус устройств", "Device status"),
    "Qurilmalar tarixi": ("История устройств", "Device history"),
    "Admin panel": ("Панель администратора", "Admin panel"),
    "Ma'lumotlar bazasi": ("База данных", "Database"),
    "Admin": ("Админ", "Admin"),
    "User": ("Пользователь", "User"),
    "Foydalanuvchi": ("Пользователь", "User"),
    "Chiqish": ("Выйти", "Log out"),
    "Menyu": ("Меню", "Menu"),
    "Panelni yig'ish": ("Свернуть панель", "Collapse sidebar"),
    "Panelni ochiq qoldirish": ("Закрепить панель", "Keep sidebar open"),
    "Yorug'/qorong'u rejim": ("Светлая/тёмная тема", "Light/dark mode"),
    "Til": ("Язык", "Language"),
    "Yopish": ("Закрыть", "Close"),
    "Ruxsat yo'q": ("Нет доступа", "Access denied"),
    "Kirish": ("Вход", "Sign in"),

    # ---------- Umumiy so'zlar / tugmalar ----------
    "Filtr": ("Фильтр", "Filter"),
    "Amallar": ("Действия", "Actions"),
    "Saqlash": ("Сохранить", "Save"),
    "Yangilash": ("Обновить", "Update"),
    "Bekor qilish": ("Отмена", "Cancel"),
    "Tahrirlash": ("Изменить", "Edit"),
    "O'chirish": ("Удалить", "Delete"),
    "Qo'shish": ("Добавить", "Add"),
    "Ko'rish": ("Просмотр", "View"),
    "Yaratish": ("Создать", "Create"),
    "Ixtiyoriy": ("Необязательно", "Optional"),
    "Izoh": ("Комментарий", "Comment"),
    "Vaqt": ("Время", "Time"),
    "Status": ("Статус", "Status"),
    "Turi": ("Тип", "Type"),
    "Modeli": ("Модель", "Model"),
    "Seria raqami": ("Серийный номер", "Serial number"),
    "Inventar raqami": ("Инвентарный номер", "Inventory number"),
    "Tabel raqami": ("Табельный номер", "Employee ID"),
    "Ism familiyasi": ("Ф.И.О.", "Full name"),
    "Telefon": ("Телефон", "Phone"),
    "Telefon raqam": ("Номер телефона", "Phone number"),
    "Bo'lim kodi": ("Код отдела", "Department code"),
    "Bo'lim nomi": ("Название отдела", "Department name"),
    "Xodim": ("Сотрудник", "Employee"),
    "Berilgan sana": ("Дата выдачи", "Issue date"),
    "Tarix": ("История", "History"),
    "Excelga eksport": ("Экспорт в Excel", "Export to Excel"),
    "Excelga eksport qilish": ("Экспортировать в Excel", "Export to Excel"),
    "Topilmadi": ("Не найдено", "Not found"),
    "Hech narsa topilmadi": ("Ничего не найдено", "Nothing found"),
    "Oldingi": ("Назад", "Previous"),
    "Keyingi": ("Далее", "Next"),
    "Oldingi sahifa": ("Предыдущая страница", "Previous page"),
    "Keyingi sahifa": ("Следующая страница", "Next page"),
    "Birinchi sahifa": ("Первая страница", "First page"),
    "Oxirgi sahifa": ("Последняя страница", "Last page"),
    "Ko'rsatilmoqda {0}–{1} / {2} ta": ("Показано {0}–{1} из {2}", "Showing {0}–{1} of {2}"),
    "{0} ta": ("{0}", "{0}"),
    "Ortga qaytish": ("Вернуться назад", "Go back"),

    # ---------- Statuslar ----------
    "Berilgan": ("Выдано", "Issued"),
    "Qaytarilgan": ("Возвращено", "Returned"),
    "Hisobdan chiqarilgan": ("Списано", "Written off"),
    "Hisobdan chiqarildi": ("Списано", "Written off"),
    "Hisobdan tiklandi (qaytarildi)": ("Восстановлено после списания (возвращено)", "Restored from write-off (returned)"),

    # ---------- Login ----------
    "Xush kelibsiz": ("Добро пожаловать", "Welcome"),
    "IT Qurilmalar Taqsimot Tizimiga kirish uchun login va parolni kiriting": (
        "Введите логин и пароль для входа в систему распределения IT-устройств",
        "Enter your login and password to sign in to the IT Equipment Distribution System"),
    "Login": ("Логин", "Login"),
    "Parol": ("Пароль", "Password"),
    "Login kiriting": ("Введите логин", "Enter login"),
    "Parol kiriting": ("Введите пароль", "Enter password"),
    "Parolni ko'rsatish": ("Показать пароль", "Show password"),
    "Parolni yashirish": ("Скрыть пароль", "Hide password"),
    "Kirish bilan bog'liq muammo bo'lsa, tizim administratoriga murojaat qiling.": (
        "Если возникли проблемы со входом, обратитесь к системному администратору.",
        "If you have trouble signing in, contact your system administrator."),
    "Avval tizimga kiring": ("Сначала войдите в систему", "Please sign in first"),
    "Login yoki parol noto'g'ri":("Неверный логин или пароль", "Invalid login or password"),
    "Urinishlar juda ko'p. Iltimos, 15 daqiqadan so'ng qayta urinib ko'ring.": (
        "Слишком много попыток. Пожалуйста, повторите через 15 минут.",
        "Too many attempts. Please try again in 15 minutes."),

    # ---------- 403 ----------
    "Sizda bu amalni bajarish huquqi yo'q.": ("У вас нет прав для выполнения этого действия.", "You do not have permission to perform this action."),
    "Kerakli huquqni administratordan so'rashingiz mumkin.": ("Вы можете запросить нужные права у администратора.", "You can request the required permission from an administrator."),

    # ---------- Dashboard ----------
    "Boshqaruv paneli": ("Панель управления", "Dashboard"),
    "Salom, {0}! Qurilmalar holati bo'yicha umumiy ko'rinish.": ("Здравствуйте, {0}! Общий обзор состояния устройств.", "Hello, {0}! Here is an overview of your devices."),
    "Jami qurilmalar": ("Всего устройств", "Total devices"),
    "Ro'yxatdagi barcha qurilmalar": ("Все устройства в списке", "All registered devices"),
    "Band (berilgan)": ("Занято (выдано)", "In use (issued)"),
    "{0}% foydalanishda": ("{0}% используется", "{0}% in use"),
    "Bo'sh (kutilmoqda)": ("Свободно (в ожидании)", "Available"),
    "Berishga tayyor": ("Готово к выдаче", "Ready to issue"),
    "{0}% jami qurilmalardan": ("{0}% от всех устройств", "{0}% of all devices"),
    "Jami xodimlar": ("Всего сотрудников", "Total employees"),
    "Ro'yxatdagi xodimlar": ("Сотрудники в списке", "Registered employees"),
    "Qurilmalar holati": ("Состояние устройств", "Device status overview"),
    "{0} ta qurilma": ("{0} устройств", "{0} devices"),
    "Bo'sh": ("Свободно", "Available"),
    "Qurilmalar turi bo'yicha": ("По типам устройств", "By device type"),
    "{0} ta tur": ("{0} типов", "{0} types"),
    "Hozircha qurilmalar yo'q": ("Пока нет устройств", "No devices yet"),
    "Bo'limlar bo'yicha (faol taqsimotlar)": ("По отделам (активные выдачи)", "By department (active assignments)"),
    "{0} ta bo'lim": ("{0} отделов", "{0} departments"),
    "Hozircha faol taqsimotlar yo'q": ("Пока нет активных выдач", "No active assignments yet"),
    "Xodim qo'shish": ("Добавить сотрудника", "Add employee"),
    "Qurilma qo'shish": ("Добавить устройство", "Add device"),

    # ---------- Xodimlar ----------
    "Xodimlar ro'yxati": ("Список сотрудников", "Employees"),
    "Yangi xodim qo'shish": ("Добавить сотрудника", "Add employee"),
    "Tabel raqami *": ("Табельный номер *", "Employee ID *"),
    "Ism familiyasi *": ("Ф.И.О. *", "Full name *"),
    "Bo'lim kodi *": ("Код отдела *", "Department code *"),
    "Bo'lim nomi *": ("Название отдела *", "Department name *"),
    "Masalan: 1234": ("Например: 1234", "e.g. 1234"),
    "Masalan: Karimov Aziz": ("Например: Каримов Азиз", "e.g. Aziz Karimov"),
    "Masalan: +998 90 123 45 67": ("Например: +998 90 123 45 67", "e.g. +998 90 123 45 67"),
    "Masalan: IT01": ("Например: IT01", "e.g. IT01"),
    "Masalan: IT bo'limi": ("Например: IT-отдел", "e.g. IT department"),
    "Hozircha xodimlar yo'q": ("Пока нет сотрудников", "No employees yet"),
    "Xodimni tahrirlash": ("Редактирование сотрудника", "Edit employee"),
    "\"{0}\" xodimini o'chirmoqchimisiz?": ("Удалить сотрудника «{0}»?", "Delete employee \"{0}\"?"),
    "Xodim qo'shildi": ("Сотрудник добавлен", "Employee added"),
    "Xodim yangilandi": ("Сотрудник обновлён", "Employee updated"),
    "Xodim o'chirildi": ("Сотрудник удалён", "Employee deleted"),
    "Xodim topilmadi": ("Сотрудник не найден", "Employee not found"),
    "Tabel raqami '{0}' allaqachon mavjud": ("Табельный номер '{0}' уже существует", "Employee ID '{0}' already exists"),
    "Bu xodimda hali qaytarilmagan qurilma bor. Avval qurilmalarni qaytarib oling.": (
        "У этого сотрудника есть невозвращённое устройство. Сначала верните устройства.",
        "This employee still has an unreturned device. Return the devices first."),
    "Bu xodimning taqsimot tarixi bor. Avval tarix yozuvlarini o'chiring.": (
        "У этого сотрудника есть история выдач. Сначала удалите записи истории.",
        "This employee has assignment history. Delete the history records first."),

    # ---------- Qurilmalar ----------
    "Qurilmalar ro'yxati": ("Список устройств", "Devices"),
    "Yangi qurilma qo'shish": ("Добавить устройство", "Add device"),
    "Qurilma turi *": ("Тип устройства *", "Device type *"),
    "Modeli *": ("Модель *", "Model *"),
    "Seria raqami *": ("Серийный номер *", "Serial number *"),
    "Inventar raqami *": ("Инвентарный номер *", "Inventory number *"),
    "Turi yozing (masalan: Notebook)": ("Введите тип (например: Notebook)", "Type a device type (e.g. Notebook)"),
    "Modelini yozing (masalan: Dell 790)": ("Введите модель (например: Dell 790)", "Type a model (e.g. Dell 790)"),
    "Masalan: SN123456789": ("Например: SN123456789", "e.g. SN123456789"),
    "Masalan: INV-001": ("Например: INV-001", "e.g. INV-001"),
    "Qurilmani tahrirlash": ("Редактирование устройства", "Edit device"),
    "Topilmadi (yangi nom qo'shish mumkin)": ("Не найдено (можно добавить новое)", "Not found (you can add a new one)"),
    "Topilmadi (yangi model qo'shish mumkin)": ("Не найдено (можно добавить новую модель)", "Not found (you can add a new model)"),
    "\"{0}\" qurilmasini o'chirmoqchimisiz?": ("Удалить устройство «{0}»?", "Delete device \"{0}\"?"),
    "Qurilma qo'shildi": ("Устройство добавлено", "Device added"),
    "Qurilma yangilandi": ("Устройство обновлено", "Device updated"),
    "Qurilma o'chirildi": ("Устройство удалено", "Device deleted"),
    "Qurilma topilmadi": ("Устройство не найдено", "Device not found"),
    "Inventar raqami '{0}' allaqachon mavjud": ("Инвентарный номер '{0}' уже существует", "Inventory number '{0}' already exists"),
    "Seriya raqami '{0}' allaqachon mavjud": ("Серийный номер '{0}' уже существует", "Serial number '{0}' already exists"),
    "Bu qurilma hali qaytarilmagan. Avval qaytarib oling.": ("Это устройство ещё не возвращено. Сначала верните его.", "This device has not been returned yet. Return it first."),
    "Bu qurilmaning taqsimot tarixi bor. Avval tarix yozuvlarini o'chiring.": (
        "У этого устройства есть история выдач. Сначала удалите записи истории.",
        "This device has assignment history. Delete the history records first."),

    # ---------- Status / Tarix ----------
    "Qurilma tarixi": ("История устройства", "Device history"),
    "Tarix yaratish": ("Создать запись", "New record"),
    "Amal *": ("Действие *", "Action *"),
    "Berish (xodimga biriktirish)": ("Выдача (закрепить за сотрудником)", "Issue (assign to employee)"),
    "Qaytarish": ("Возврат", "Return"),
    "Hisobdan chiqarish": ("Списание", "Write off"),
    "Qurilma (inventar raqami) *": ("Устройство (инвентарный номер) *", "Device (inventory number) *"),
    "Xodim (tabel raqami) *": ("Сотрудник (табельный номер) *", "Employee (employee ID) *"),
    "Vaqt *": ("Время *", "Time *"),
    "Inventar raqamini yozing...": ("Введите инвентарный номер...", "Type an inventory number..."),
    "Tabel raqamini yozing...": ("Введите табельный номер...", "Type an employee ID..."),
    "Diqqat: hisobdan chiqarilgan qurilma \"Berish\" orqali qayta tiklanishi mumkin.": (
        "Внимание: списанное устройство можно восстановить через «Выдачу».",
        "Note: a written-off device can be restored via \"Issue\"."),
    "Tarix yozuvini tahrirlash": ("Редактирование записи истории", "Edit history record"),
    "Qurilma statusi": ("Статус устройства", "Device status"),
    "Tahrirlanayotgan qurilmaning joriy statusini o'zgartiradi": ("Изменяет текущий статус редактируемого устройства", "Changes the current status of the device being edited"),
    "Hozircha taqsimot yozuvlari yo'q": ("Пока нет записей о выдаче", "No assignment records yet"),
    "Ism:": ("Ф.И.О.:", "Name:"),
    "Turi:": ("Тип:", "Type:"),
    "Modeli:": ("Модель:", "Model:"),
    "Seria raqami:": ("Серийный номер:", "Serial number:"),
    "Status:": ("Статус:", "Status:"),
    "Xodim:": ("Сотрудник:", "Employee:"),
    "Bo'lim nomi:": ("Отдел:", "Department:"),
    "Bo'lim kodi:": ("Код отдела:", "Department code:"),
    "Bu qurilma hisobdan chiqarilgan. Berilsa, u qayta hisobga olinadi (tiklanadi).": (
        "Это устройство списано. При выдаче оно будет снова поставлено на учёт (восстановлено).",
        "This device is written off. Issuing it will put it back on record (restore it)."),
    "Bu qurilma hisobdan chiqarilgan. Qaytarilsa, u qayta hisobga olinadi va \"Qaytarilgan\" holatiga o'tadi.": (
        "Это устройство списано. При возврате оно будет снова поставлено на учёт и получит статус «Возвращено».",
        "This device is written off. Returning it will put it back on record with the \"Returned\" status."),
    "Iltimos, qurilmani tanlang (inventar raqamini yozing).": ("Пожалуйста, выберите устройство (введите инвентарный номер).", "Please select a device (type the inventory number)."),
    "Iltimos, xodimni tanlang (tabel raqamini yozing).": ("Пожалуйста, выберите сотрудника (введите табельный номер).", "Please select an employee (type the employee ID)."),
    "Iltimos, amal va mos qurilma/taqsimotni tanlang.": ("Пожалуйста, выберите действие и устройство.", "Please select an action and a device."),
    "Iltimos, vaqtni belgilang.": ("Пожалуйста, укажите время.", "Please set the time."),
    "Ma'lumot topilmadi": ("Данные не найдены", "Data not found"),
    "Bu tarix yozuvini o'chirishni tasdiqlaysizmi?": ("Удалить эту запись истории?", "Delete this history record?"),
    "Qurilma muvaffaqiyatli berildi": ("Устройство успешно выдано", "Device issued successfully"),
    "Qurilma qaytarildi": ("Устройство возвращено", "Device returned"),
    "Qurilma hisobdan chiqarildi": ("Устройство списано", "Device written off"),
    "Qurilma hisobdan tiklandi va qaytarildi": ("Устройство восстановлено и возвращено", "Device restored and returned"),
    "Tarix yozuvi tahrirlandi": ("Запись истории изменена", "History record updated"),
    "Tarix yozuvi o'chirildi": ("Запись истории удалена", "History record deleted"),
    "Taqsimot topilmadi": ("Запись о выдаче не найдена", "Assignment not found"),
    "Sana vaqt formati noto'g'ri": ("Неверный формат даты и времени", "Invalid date/time format"),
    "Bu taqsimot allaqachon qaytarilgan": ("Эта выдача уже возвращена", "This assignment has already been returned"),
    "Bu qurilma allaqachon hisobdan chiqarilgan": ("Это устройство уже списано", "This device is already written off"),
    "Bu qurilma hisobdan chiqarilmagan": ("Это устройство не списано", "This device is not written off"),
    "Noto'g'ri status": ("Неверный статус", "Invalid status"),

    # ---------- Admin ----------
    "Yangi foydalanuvchi": ("Новый пользователь", "New user"),
    "Foydalanuvchilar": ("Пользователи", "Users"),
    "Rol": ("Роль", "Role"),
    "Huquqlar": ("Права", "Permissions"),
    "To'liq": ("Полные", "Full"),
    "{0} ta huquq": ("{0} прав", "{0} permissions"),
    "(siz)": ("(вы)", "(you)"),
    "Login *": ("Логин *", "Login *"),
    "Parol *": ("Пароль *", "Password *"),
    "Masalan: karimov": ("Например: karimov", "e.g. karimov"),
    "Kamida 4 belgi": ("Минимум 4 символа", "At least 4 characters"),
    "User (cheklangan huquqlar)": ("Пользователь (ограниченные права)", "User (limited permissions)"),
    "Admin (to'liq huquqlar)": ("Администратор (полные права)", "Admin (full permissions)"),
    "Foydalanuvchini tahrirlash": ("Редактирование пользователя", "Edit user"),
    "Parolni yangilash": ("Смена пароля", "Change password"),
    "Yangi parol *": ("Новый пароль *", "New password *"),
    "\"{0}\" foydalanuvchisini o'chirmoqchimisiz?": ("Удалить пользователя «{0}»?", "Delete user \"{0}\"?"),
    "Foydalanuvchi qo'shildi": ("Пользователь добавлен", "User added"),
    "Foydalanuvchi yangilandi": ("Пользователь обновлён", "User updated"),
    "Foydalanuvchi o'chirildi": ("Пользователь удалён", "User deleted"),
    "Foydalanuvchi topilmadi": ("Пользователь не найден", "User not found"),
    "O'z rolingizni o'zgartira olmaysiz": ("Нельзя изменить собственную роль", "You cannot change your own role"),
    "O'zingizni o'chira olmaysiz": ("Нельзя удалить самого себя", "You cannot delete yourself"),
    "Yagona adminni o'chira olmaysiz": ("Нельзя удалить единственного администратора", "You cannot delete the only admin"),
    "Parol kamida 4 belgidan iborat bo'lishi kerak": ("Пароль должен содержать минимум 4 символа", "Password must be at least 4 characters"),
    "Parol yangilandi": ("Пароль обновлён", "Password updated"),
    "Login '{0}' allaqachon mavjud": ("Логин '{0}' уже существует", "Login '{0}' already exists"),
    "Noto'g'ri qiymat ({0}): {1}": ("Неверное значение ({0}): {1}", "Invalid value ({0}): {1}"),
    "Faqat admin kirishi mumkin": ("Доступ только для администратора", "Admins only"),

    # ---------- Huquqlar ----------
    "Huquqlarni boshqarish": ("Управление правами", "Manage permissions"),
    "Admin panelga qaytish": ("Вернуться в панель администратора", "Back to admin panel"),
    "Foydalanuvchini tanlang": ("Выберите пользователя", "Select a user"),
    "Foydalanuvchi tanlang": ("Выберите пользователя", "Select a user"),
    "{0} — admin rolga ega. Adminlarda barcha huquqlar doimiy ochiq, ularni cheklab bo'lmaydi.": (
        "{0} — администратор. У администраторов все права открыты постоянно, их нельзя ограничить.",
        "{0} is an admin. Admins always have all permissions; they cannot be restricted."),
    "{0} uchun huquqlar": ("Права пользователя {0}", "Permissions for {0}"),
    "Sahifa": ("Страница", "Page"),
    "Huquqlarni saqlash": ("Сохранить права", "Save permissions"),
    "Huquqlar saqlandi": ("Права сохранены", "Permissions saved"),
    "Izoh:": ("Примечание:", "Note:"),
    "(Qurilmalar statusi) — faqat ko'rish (read-only).": ("(Статус устройств) — только просмотр.", "(Device status) is view-only."),
    "(Qurilmalar tarixi): \"Qo'shish\" = berish/qaytarish/hisobdan chiqarish (yangi tarix yozuvi), \"Tahrirlash\" = yozuvni to'liq tahrirlash (qurilma/xodim/vaqt/izoh), \"O'chirish\" = yozuvni o'chirish (hamma yozuv, eng so'nggisi ham).": (
        "(История устройств): «Добавить» = выдача/возврат/списание (новая запись), «Изменить» = полное редактирование записи (устройство/сотрудник/время/комментарий), «Удалить» = удаление записи (любой, включая последнюю).",
        "(Device history): \"Add\" = issue/return/write off (new record), \"Edit\" = fully edit a record (device/employee/time/comment), \"Delete\" = delete a record (any, including the latest)."),

    # ---------- Foydalanuvchini bloklash ----------
    "Holat": ("Состояние", "State"),
    "Faol": ("Активен", "Active"),
    "Bloklangan": ("Заблокирован", "Blocked"),
    "Bloklash": ("Заблокировать", "Block"),
    "Faollashtirish": ("Разблокировать", "Unblock"),
    "\"{0}\" foydalanuvchisini bloklaysizmi? U tizimga kira olmaydi.": (
        "Заблокировать пользователя «{0}»? Он не сможет войти в систему.",
        "Block user \"{0}\"? They won't be able to sign in."),
    "O'z hisobingizni bloklay olmaysiz": ("Нельзя заблокировать собственную учётную запись", "You cannot block your own account"),
    "Oxirgi faol adminni bloklay olmaysiz": ("Нельзя заблокировать последнего активного администратора", "You cannot block the last active admin"),
    "Foydalanuvchi faollashtirildi": ("Пользователь разблокирован", "User unblocked"),
    "Foydalanuvchi bloklandi": ("Пользователь заблокирован", "User blocked"),
    "Hisobingiz o'chirilgan. Administratorga murojaat qiling.": (
        "Ваша учётная запись заблокирована. Обратитесь к администратору.",
        "Your account has been blocked. Please contact an administrator."),

    # ---------- Exceldan import ----------
    "Amal": ("Действие", "Action"),
    "Exceldan import": ("Импорт из Excel", "Import from Excel"),
    "Excel faylni tanlang (.xlsx)": ("Выберите файл Excel (.xlsx)", "Choose an Excel file (.xlsx)"),
    "Ustunlar:": ("Столбцы:", "Columns:"),
    "Birinchi qator — sarlavha. Ustunlar tartibi va tili (UZ / RU / EN) ahamiyatsiz, ortiqcha ustunlar e'tiborga olinmaydi.": (
        "Первая строка — заголовок. Порядок и язык столбцов (UZ / RU / EN) не важны, лишние столбцы игнорируются.",
        "The first row is the header. Column order and language (UZ / RU / EN) don't matter; extra columns are ignored."),
    "Avval barcha qatorlar tekshiriladi: bitta xato bo'lsa ham hech narsa o'zgartirilmaydi.": (
        "Сначала проверяются все строки: при любой ошибке ничего не изменяется.",
        "All rows are checked first: if there is any error, nothing is changed."),
    "Shablonni yuklab olish": ("Скачать шаблон", "Download template"),
    "Import qilish": ("Импортировать", "Import"),
    "Yuklanmoqda...": ("Загрузка...", "Uploading..."),
    "Yangi tabel raqamli xodimlar qo'shiladi, mavjudlari yangilanadi.": (
        "Сотрудники с новыми табельными номерами добавляются, существующие — обновляются.",
        "Employees with new IDs are added, existing ones are updated."),
    "Yangi inventar raqamli qurilmalar qo'shiladi, mavjudlari yangilanadi. Status o'zgarmaydi (u Qurilmalar tarixi orqali o'zgaradi).": (
        "Устройства с новыми инвентарными номерами добавляются, существующие — обновляются. Статус не меняется (он меняется через историю устройств).",
        "Devices with new inventory numbers are added, existing ones are updated. Status is not changed (it changes via Device history)."),
    "Amal: Berish (tabel raqami kerak), Qaytarish yoki Hisobdan chiqarish. Qatorlar vaqt tartibida bajariladi; vaqt qurilmaning oxirgi yozuvidan oldin bo'lmasligi kerak.": (
        "Действие: Выдача (нужен табельный номер), Возврат или Списание. Строки выполняются по времени; время не может быть раньше последней записи устройства.",
        "Action: Issue (employee ID required), Return or Write off. Rows are applied in time order; the time can't be earlier than the device's latest record."),
    "Yangi loginlar qo'shiladi (parol majburiy), mavjudlari yangilanadi; parol ustuni bo'sh bo'lsa, parol o'zgarmaydi. Rol: admin yoki user.": (
        "Новые логины добавляются (пароль обязателен), существующие — обновляются; если пароль пуст, он не меняется. Роль: admin или user.",
        "New logins are added (password required), existing ones are updated; an empty password leaves it unchanged. Role: admin or user."),
    "{0}-qator": ("Строка {0}", "Row {0}"),
    "… va yana {0} ta xato": ("… и ещё ошибок: {0}", "… and {0} more errors"),
    "Import bekor qilindi — hech narsa o'zgartirilmadi. Xatolar soni: {0}": (
        "Импорт отменён — ничего не изменено. Ошибок: {0}",
        "Import cancelled — nothing was changed. Errors: {0}"),
    "Import tugadi: {0} ta qo'shildi, {1} ta yangilandi": ("Импорт завершён: добавлено {0}, обновлено {1}", "Import finished: {0} added, {1} updated"),
    "Import tugadi: {0} ta amal bajarildi": ("Импорт завершён: выполнено действий: {0}", "Import finished: {0} actions applied"),
    "Fayl tanlanmagan": ("Файл не выбран", "No file selected"),
    "Fayl juda katta (ko'pi bilan {0} MB)": ("Файл слишком большой (не более {0} МБ)", "File is too large (max {0} MB)"),
    "Fayl .xlsx (Excel) formatida bo'lishi kerak": ("Файл должен быть в формате .xlsx (Excel)", "The file must be an .xlsx (Excel) file"),
    "Majburiy ustun(lar) topilmadi: {0}": ("Не найдены обязательные столбцы: {0}", "Required column(s) not found: {0}"),
    "Juda ko'p qator (ko'pi bilan {0} ta)": ("Слишком много строк (не более {0})", "Too many rows (max {0})"),
    "Fayl bo'sh": ("Файл пуст", "The file is empty"),
    "Faylda ma'lumot qatorlari yo'q": ("В файле нет строк с данными", "The file has no data rows"),
    "\"{0}\" juda uzun (ko'pi bilan {1} belgi)": ("«{0}» слишком длинное (не более {1} символов)", "\"{0}\" is too long (max {1} characters)"),
    "\"{0}\" bo'sh": ("«{0}» не заполнено", "\"{0}\" is empty"),
    "Tabel raqami '{0}' faylda takrorlangan ({1}-qatorda ham bor)": ("Табельный номер '{0}' повторяется в файле (также в строке {1})", "Employee ID '{0}' is duplicated in the file (also in row {1})"),
    "Tabel raqami '{0}' allaqachon mavjud (yangilash uchun tahrirlash huquqi kerak)": ("Табельный номер '{0}' уже существует (для обновления нужны права на изменение)", "Employee ID '{0}' already exists (edit permission is required to update)"),
    "Sana noto'g'ri: '{0}' (masalan: 25.11.2026)": ("Неверная дата: '{0}' (например: 25.11.2026)", "Invalid date: '{0}' (e.g. 25.11.2026)"),
    "Inventar raqami '{0}' faylda takrorlangan ({1}-qatorda ham bor)": ("Инвентарный номер '{0}' повторяется в файле (также в строке {1})", "Inventory number '{0}' is duplicated in the file (also in row {1})"),
    "Inventar raqami '{0}' allaqachon mavjud (yangilash uchun tahrirlash huquqi kerak)": ("Инвентарный номер '{0}' уже существует (для обновления нужны права на изменение)", "Inventory number '{0}' already exists (edit permission is required to update)"),
    "Seriya raqami '{0}' faylda takrorlangan ({1}-qatorda ham bor)": ("Серийный номер '{0}' повторяется в файле (также в строке {1})", "Serial number '{0}' is duplicated in the file (also in row {1})"),
    "Seriya raqami '{0}' boshqa qurilmada bor (inventar {1})": ("Серийный номер '{0}' уже у другого устройства (инв. {1})", "Serial number '{0}' belongs to another device (inventory {1})"),
    "Login 3–50 belgidan iborat bo'lishi kerak: '{0}'": ("Логин должен содержать 3–50 символов: '{0}'", "Login must be 3–50 characters: '{0}'"),
    "Rol noto'g'ri: '{0}' (admin yoki user)": ("Неверная роль: '{0}' (admin или user)", "Invalid role: '{0}' (admin or user)"),
    "Yangi foydalanuvchi '{0}' uchun parol kerak": ("Для нового пользователя '{0}' нужен пароль", "A password is required for new user '{0}'"),
    "Login '{0}' faylda takrorlangan ({1}-qatorda ham bor)": ("Логин '{0}' повторяется в файле (также в строке {1})", "Login '{0}' is duplicated in the file (also in row {1})"),
    "Qurilma topilmadi: inventar '{0}'": ("Устройство не найдено: инв. '{0}'", "Device not found: inventory '{0}'"),
    "Amal noto'g'ri: '{0}' (Berish, Qaytarish yoki Hisobdan chiqarish)": ("Неверное действие: '{0}' (Выдача, Возврат или Списание)", "Invalid action: '{0}' (Issue, Return or Write off)"),
    "Berish uchun \"Tabel raqami\" kerak": ("Для выдачи нужен «Табельный номер»", "\"Employee ID\" is required to issue"),
    "Xodim topilmadi: tabel '{0}'": ("Сотрудник не найден: таб. '{0}'", "Employee not found: ID '{0}'"),
    "Vaqt noto'g'ri: '{0}' (masalan: 25.11.2026 14:30)": ("Неверное время: '{0}' (например: 25.11.2026 14:30)", "Invalid time: '{0}' (e.g. 25.11.2026 14:30)"),
    "Vaqt qurilmaning oxirgi yozuvidan ({0}) oldin bo'lishi mumkin emas": ("Время не может быть раньше последней записи устройства ({0})", "Time can't be earlier than the device's latest record ({0})"),
    "Qurilma '{0}' berilmagan — qaytarib bo'lmaydi": ("Устройство '{0}' не выдано — вернуть нельзя", "Device '{0}' is not issued — it can't be returned"),
    "Qurilma '{0}' allaqachon hisobdan chiqarilgan": ("Устройство '{0}' уже списано", "Device '{0}' is already written off"),

    # ---------- Ma'lumotlar bazasi ----------
    "SQL so'rov": ("SQL-запрос", "SQL query"),
    "Jadvallar": ("Таблицы", "Tables"),
    "Bazadagi barcha jadvallar. Jadvalni ochish uchun nomini yoki \"Ko'rish\" tugmasini bosing.": (
        "Все таблицы базы. Чтобы открыть таблицу, нажмите на её название или кнопку «Просмотр».",
        "All database tables. Click a table name or \"View\" to open it."),
    "Jadval": ("Таблица", "Table"),
    "Qatorlar": ("Строки", "Rows"),
    "Ustunlar": ("Столбцы", "Columns"),
    "Struktura": ("Структура", "Structure"),
    "({0} ta qator)": ("({0} строк)", "({0} rows)"),
    "Qatorlarda qidirish...": ("Поиск по строкам...", "Search rows..."),
    "Hech qator yo'q": ("Нет строк", "No rows"),
    "Ushbu qatorni o'chirishni tasdiqlaysizmi?\nDiqqat: bog'liq ma'lumotlar ham o'chirilishi mumkin.": (
        "Удалить эту строку?\nВнимание: связанные данные тоже могут быть удалены.",
        "Delete this row?\nWarning: related data may also be deleted."),
    "Qatorlarni ko'rish": ("Просмотр строк", "View rows"),
    "Ustunlar ({0} ta)": ("Столбцы ({0})", "Columns ({0})"),
    "Jami qatorlar:": ("Всего строк:", "Total rows:"),
    "Nom": ("Имя", "Name"),
    "Kalit": ("Ключ", "Key"),
    "Ha": ("Да", "Yes"),
    "Yo'q": ("Нет", "No"),
    "— Qator #{0}": ("— Строка #{0}", "— Row #{0}"),
    "— Struktura": ("— Структура", "— Structure"),
    "Qatorlarga qaytish": ("Вернуться к строкам", "Back to rows"),
    "Qatorni tahrirlash": ("Редактирование строки", "Edit row"),
    "Qiymatlarni o'zgartiring va \"Saqlash\" ni bosing. Bo'sh qoldirilgan maydonlar NULL bo'lib qoladi (ruxsat berilgan ustunlar uchun).": (
        "Измените значения и нажмите «Сохранить». Пустые поля станут NULL (для столбцов, где это разрешено).",
        "Change the values and click \"Save\". Empty fields become NULL (where the column allows it)."),
    "Majburiy": ("Обязательно", "Required"),
    "1 (Ha)": ("1 (Да)", "1 (Yes)"),
    "0 (Yo'q)": ("0 (Нет)", "0 (No)"),
    "Tasdiqlash kerak": ("Требуется подтверждение", "Confirmation required"),
    "Bu so'rov xavfli DDL / bazani o'zgartiruvchi amal o'z ichiga oladi (masalan, DROP, ALTER, CREATE, PRAGMA). Bajarishdan oldin tasdiqlang — amal bekor qilib bo'lmaydi.": (
        "Этот запрос содержит опасную DDL-операцию, изменяющую базу (например, DROP, ALTER, CREATE, PRAGMA). Подтвердите перед выполнением — действие нельзя отменить.",
        "This query contains a dangerous DDL / schema-changing operation (e.g. DROP, ALTER, CREATE, PRAGMA). Confirm before running — it cannot be undone."),
    "Ha, bajarish": ("Да, выполнить", "Yes, run it"),
    "SQL so'rovini bajarish": ("Выполнение SQL-запроса", "Run an SQL query"),
    "SELECT, INSERT, UPDATE, DELETE va boshqa SQL so'rovlarini bajarishingiz mumkin. Diqqat: o'zgarishlar darhol saqlanadi. DDL (DROP/ALTER/CREATE/PRAGMA...) so'rovlari uchun qo'shimcha tasdiq so'raladi.": (
        "Можно выполнять SELECT, INSERT, UPDATE, DELETE и другие SQL-запросы. Внимание: изменения сохраняются сразу. Для DDL-запросов (DROP/ALTER/CREATE/PRAGMA...) требуется дополнительное подтверждение.",
        "You can run SELECT, INSERT, UPDATE, DELETE and other SQL queries. Note: changes are saved immediately. DDL queries (DROP/ALTER/CREATE/PRAGMA...) require extra confirmation."),
    "SQL so'rovi": ("SQL-запрос", "SQL query"),
    "Masalan: SELECT * FROM qurilmalar LIMIT 10": ("Например: SELECT * FROM qurilmalar LIMIT 10", "e.g. SELECT * FROM qurilmalar LIMIT 10"),
    "Bajarish": ("Выполнить", "Run"),
    "Xato": ("Ошибка", "Error"),
    "Natija": ("Результат", "Result"),
    "{0} ta qator qaytarildi": ("Возвращено строк: {0}", "{0} rows returned"),
    "(faqat 1000 ta ko'rsatiladi)": ("(показаны только 1000)", "(only 1000 shown)"),
    "Natija bo'sh": ("Результат пуст", "Empty result"),
    "Amal muvaffaqiyatli bajarildi. Ta'sirlangan qatorlar:": ("Операция выполнена. Затронуто строк:", "Done. Rows affected:"),
    "So'rov bo'sh": ("Пустой запрос", "Empty query"),
    "Jadval topilmadi": ("Таблица не найдена", "Table not found"),
    "Jadvalda boshli kalit (PK) yo'q": ("В таблице нет первичного ключа (PK)", "The table has no primary key (PK)"),
    "Qator topilmadi": ("Строка не найдена", "Row not found"),
    "Qator yangilandi": ("Строка обновлена", "Row updated"),
    "Qator o'chirildi": ("Строка удалена", "Row deleted"),
    "Xatolik: qator saqlanmadi (qiymatlarni tekshiring)": ("Ошибка: строка не сохранена (проверьте значения)", "Error: row not saved (check the values)"),
    "Xatolik: qator o'chirilmadi (bog'liq ma'lumotlar bor)": ("Ошибка: строка не удалена (есть связанные данные)", "Error: row not deleted (related data exists)"),

    # ---------- Dalolatnoma ----------
    "Dalolatnoma": ("Акт", "Handover act"),
    "Qabul qilish-topshirish dalolatnomasini chop etasizmi?": ("Распечатать акт приёма-передачи?", "Print the handover act?"),
    "Xodimdagi qurilmalar dalolatnomasi": ("Акт на все устройства сотрудника", "Act for all devices held by the employee"),
    "Bu yozuvga xodim biriktirilmagan — dalolatnoma tuzilmaydi": ("К этой записи не привязан сотрудник — акт не составляется", "No employee is linked to this record — no act can be made"),
    "Bu xodimda hozir qurilma yo'q": ("У сотрудника сейчас нет устройств", "This employee currently has no devices"),
    "Chop etish / PDF": ("Печать / PDF", "Print / PDF"),
    "Topshirish (berish)": ("Передача (выдача)", "Handover (issue)"),
    "Qabul qilish (qaytarish)": ("Приём (возврат)", "Acceptance (return)"),
    "Orqaga": ("Назад", "Back"),
    "Chop etishdan oldin matnni bosib tahrirlash mumkin. PDF uchun: Chop etish → \"PDF sifatida saqlash\".": (
        "Перед печатью текст можно изменить, нажав на него. Для PDF: Печать → «Сохранить как PDF».",
        "You can click the text to edit it before printing. For PDF: Print → \"Save as PDF\"."),
    "Qurilmalarni qabul qilish-topshirish dalolatnomasi": ("Акт приёма-передачи устройств", "Equipment handover act"),
    "IT xizmati": ("IT-служба", "IT department"),
    "tabel № {0}": ("таб. № {0}", "employee ID {0}"),
    "Ushbu dalolatnoma {0} quyida ko'rsatilgan qurilmalarni xodim {1} ga foydalanish uchun topshirgani va xodim ularni qabul qilib olgani haqida tuzildi.": (
        "Настоящий акт составлен о том, что {0} передал(а) сотруднику {1} в пользование нижеуказанные устройства, а сотрудник их принял(а).",
        "This act certifies that {0} handed over the devices listed below to employee {1} for use, and the employee accepted them."),
    "Ushbu dalolatnoma xodim {1} quyida ko'rsatilgan qurilmalarni {0} ga qaytarib topshirgani va {0} ularni qabul qilib olgani haqida tuzildi.": (
        "Настоящий акт составлен о том, что сотрудник {1} вернул(а) нижеуказанные устройства в {0}, а {0} их принял(а).",
        "This act certifies that employee {1} returned the devices listed below to {0}, and {0} accepted them."),
    "Soni": ("Кол-во", "Qty"),
    "Holati": ("Состояние", "Condition"),
    "Soz": ("Исправно", "Working"),
    "Jami": ("Итого", "Total"),
    "Qurilmalar ishchi holatda, tashqi shikastlarsiz va to'liq komplektda topshirildi. Qabul qiluvchi ularni ehtiyotkorlik bilan saqlash, faqat xizmat maqsadlarida foydalanish va ishdan bo'shaganda yoki talab qilinganda qaytarib topshirish majburiyatini oladi.": (
        "Устройства переданы в рабочем состоянии, без внешних повреждений и в полной комплектации. Получатель обязуется бережно их хранить, использовать только в служебных целях и вернуть при увольнении или по требованию.",
        "The devices were handed over in working order, without external damage and complete. The recipient undertakes to keep them with care, use them for work purposes only and return them on leaving or on request."),
    "Qurilmalar ko'zdan kechirildi va qabul qilib olindi; ularning holati jadvalda ko'rsatilgan.": (
        "Устройства осмотрены и приняты; их состояние указано в таблице.",
        "The devices were inspected and accepted; their condition is shown in the table."),
    "Dalolatnoma ikki nusxada tuzildi, har bir tomonga bittadan.": (
        "Акт составлен в двух экземплярах, по одному для каждой стороны.",
        "This act is made in two copies, one for each party."),
    "Topshirdi": ("Передал", "Handed over by"),
    "Qabul qildi": ("Принял", "Received by"),
    "(imzo)": ("(подпись)", "(signature)"),
    "y.": ("г.", ""),

    # ---------- QR yorliqlar va qurilma kartasi ----------
    "QR yorliqlar": ("QR-этикетки", "QR labels"),
    "QR yorliq": ("QR-этикетка", "QR label"),
    "QR kod": ("QR-код", "QR code"),
    "Filtrlangan qurilmalar uchun QR yorliqlarni chop etish": ("Печать QR-этикеток для отфильтрованных устройств", "Print QR labels for the filtered devices"),
    "Chop etish": ("Печать", "Print"),
    "O'lcham:": ("Размер:", "Size:"),
    "Kichik": ("Малый", "Small"),
    "O'rta": ("Средний", "Medium"),
    "Katta": ("Большой", "Large"),
    "{0} ta yorliq": ("Этикеток: {0}", "{0} labels"),
    "Diqqat: QR kodlardagi manzil ({0}) faqat shu kompyuterda ochiladi — telefonda skanerlansa ishlamaydi.": (
        "Внимание: адрес в QR-кодах ({0}) открывается только на этом компьютере — при сканировании телефоном он не сработает.",
        "Warning: the address in the QR codes ({0}) only opens on this computer — scanning with a phone will not work."),
    "Sozlamalarda tizim manzilini kiriting": ("Укажите адрес системы в настройках", "Set the system address in Settings"),
    "Administratorga murojaat qiling.": ("Обратитесь к администратору.", "Contact the administrator."),
    "Juda ko'p qurilma tanlandi: {0} tadan faqat birinchi {1} tasi ko'rsatildi. Filtr bilan kamaytiring.": (
        "Выбрано слишком много устройств: из {0} показаны только первые {1}. Сузьте фильтр.",
        "Too many devices selected: only the first {1} of {0} are shown. Narrow the filter."),
    "Qurilma kartasi": ("Карточка устройства", "Device card"),
    "To'liq tarix": ("Полная история", "Full history"),
    "Hozir kimda:": ("Сейчас у:", "Currently with:"),
    "Berilgan vaqti:": ("Выдано:", "Issued:"),
    "So'nggi harakatlar": ("Последние действия", "Recent activity"),
    "{0} tadan {1} tasi": ("{1} из {0}", "{1} of {0}"),

    # ---------- Sozlamalar ----------
    "Sozlamalar": ("Настройки", "Settings"),
    "Sozlamalar saqlandi": ("Настройки сохранены", "Settings saved"),
    "Tashkilot": ("Организация", "Organization"),
    "Dalolatnoma va QR yorliqlarda ko'rsatiladi.": ("Отображается в актах и на QR-этикетках.", "Shown on handover acts and QR labels."),
    "Tashkilot nomi": ("Название организации", "Organization name"),
    "Masalan: Namuna MChJ": ("Например: ООО «Пример»", "e.g. Example LLC"),
    "Bo'lim (IT xizmati)": ("Подразделение (IT-служба)", "Department (IT service)"),
    "Masalan: Axborot texnologiyalari bo'limi": ("Например: Отдел информационных технологий", "e.g. Information Technology Department"),
    "Shahar / joy": ("Город / место", "City / place"),
    "Masalan: Toshkent sh.": ("Например: г. Ташкент", "e.g. Tashkent"),
    "IT xizmati tomonidan imzolovchi shaxs (qurilmani topshiruvchi yoki qabul qiluvchi).": (
        "Лицо, подписывающее акт со стороны IT-службы (передающее или принимающее устройство).",
        "The person who signs for the IT department (hands over or receives the device)."),
    "Lavozimi": ("Должность", "Position"),
    "F.I.Sh.": ("Ф.И.О.", "Full name"),
    "Masalan: IT bo'limi boshlig'i": ("Например: Начальник IT-отдела", "e.g. Head of IT"),
    "Tizim manzili (QR kodlar uchun)": ("Адрес системы (для QR-кодов)", "System address (for QR codes)"),
    "QR kod skanerlanganda telefonda ochiladigan manzil, masalan https://192.168.1.10. Bo'sh bo'lsa — yorliqlar chop etilgan sahifa manzili ishlatiladi.": (
        "Адрес, который откроется на телефоне при сканировании QR-кода, например https://192.168.1.10. Если пусто — используется адрес страницы, с которой печатаются этикетки.",
        "The address a phone opens when it scans a QR code, e.g. https://192.168.1.10. If empty, the address of the page the labels are printed from is used."),
    "Diqqat: hozirgi manzil (localhost) faqat shu kompyuterda ochiladi — QR kodlar telefonda ishlamaydi. Server IP manzilini kiriting.": (
        "Внимание: текущий адрес (localhost) открывается только на этом компьютере — QR-коды не будут работать на телефоне. Укажите IP-адрес сервера.",
        "Warning: the current address (localhost) only opens on this computer — QR codes won't work on phones. Enter the server's IP address."),
    "Tizim manzili http:// yoki https:// bilan boshlanishi kerak": ("Адрес системы должен начинаться с http:// или https://", "The system address must start with http:// or https://"),

    # ---------- Logotip ----------
    "Logotip": ("Логотип", "Logo"),
    "Logotip yo'q": ("Логотипа нет", "No logo"),
    "Yuklash": ("Загрузить", "Upload"),
    "Yon panel, kirish sahifasi va dalolatnomada ko'rsatiladi. PNG, JPG, WEBP yoki GIF, 1 MB gacha.": (
        "Показывается в боковой панели, на странице входа и в акте. PNG, JPG, WEBP или GIF, до 1 МБ.",
        "Shown in the sidebar, on the sign-in page and on handover acts. PNG, JPG, WEBP or GIF, up to 1 MB."),
    "Logotip saqlandi": ("Логотип сохранён", "Logo saved"),
    "Logotip o'chirildi": ("Логотип удалён", "Logo removed"),
    "Logotip fayli 1 MB dan katta bo'lmasligi kerak": ("Файл логотипа должен быть не больше 1 МБ", "The logo file must be 1 MB or smaller"),
    "Logotip PNG, JPG, WEBP yoki GIF rasm bo'lishi kerak": ("Логотип должен быть изображением PNG, JPG, WEBP или GIF", "The logo must be a PNG, JPG, WEBP or GIF image"),
    "Logotipni o'chirishni tasdiqlaysizmi?": ("Удалить логотип?", "Remove the logo?"),

    # ---------- Qurilma turlari ----------
    "Qurilma turlari": ("Типы устройств", "Device types"),
    "Nomini o'zgartirish barcha qurilmalarga qo'llanadi. Boshqa mavjud tur nomini yozsangiz, ikkalasi birlashadi.": (
        "Переименование применяется ко всем устройствам. Если указать имя другого существующего типа, они объединятся.",
        "Renaming applies to all devices. Entering the name of another existing type merges the two."),
    "Qurilmalar soni": ("Кол-во устройств", "Devices"),
    "Yangi nom": ("Новое название", "New name"),
    "Yangi nom bo'sh bo'lmasligi kerak": ("Новое название не может быть пустым", "The new name cannot be empty"),
    "Nom juda uzun (ko'pi bilan 50 belgi)": ("Слишком длинное название (не более 50 символов)", "Name too long (50 characters max)"),
    "Turi o'zgartirildi: {0} ta qurilma": ("Тип изменён: устройств — {0}", "Type renamed: {0} devices"),
    "{0} ta qurilmaning turi o'zgartiriladi. Davom etasizmi?": ("Будет изменён тип у {0} устройств. Продолжить?", "The type of {0} devices will be changed. Continue?"),

    # ---------- Qo'shimcha maydonlar ----------
    "Qo'shimcha maydonlar": ("Дополнительные поля", "Custom fields"),
    "Qurilmalar uchun o'zingizning maydonlaringiz: masalan MAC manzil, IP manzil, kafolat muddati, narxi, joylashuvi. Ular jadvalda, formada, qurilma kartasida va Excel'da chiqadi.": (
        "Собственные поля для устройств: например MAC-адрес, IP-адрес, срок гарантии, цена, местоположение. Они показываются в таблице, форме, карточке устройства и в Excel.",
        "Your own fields for devices, e.g. MAC address, IP address, warranty end, price, location. They appear in the table, the form, the device card and in Excel."),
    "Nomi": ("Название", "Name"),
    "Tartib": ("Порядок", "Order"),
    "Matn": ("Текст", "Text"),
    "Sana": ("Дата", "Date"),
    "Son": ("Число", "Number"),
    "Hozircha qo'shimcha maydonlar yo'q": ("Дополнительных полей пока нет", "No custom fields yet"),
    "Yangi maydon nomi (masalan: MAC manzil)": ("Название нового поля (например: MAC-адрес)", "New field name (e.g. MAC address)"),
    "Maydon qo'shildi": ("Поле добавлено", "Field added"),
    "Maydon yangilandi": ("Поле обновлено", "Field updated"),
    "Maydon o'chirildi": ("Поле удалено", "Field deleted"),
    "Maydon topilmadi": ("Поле не найдено", "Field not found"),
    "Maydon nomi bo'sh bo'lmasligi kerak": ("Название поля не может быть пустым", "The field name cannot be empty"),
    "Nom juda uzun (ko'pi bilan 100 belgi)": ("Слишком длинное название (не более 100 символов)", "Name too long (100 characters max)"),
    "Noto'g'ri maydon turi": ("Неверный тип поля", "Invalid field type"),
    "Bu nom standart ustun nomi bilan bir xil": ("Это название совпадает со стандартным столбцом", "This name matches a standard column"),
    "Bu nomdagi maydon allaqachon bor": ("Поле с таким названием уже есть", "A field with this name already exists"),
    "\"{0}\" maydoni va uning barcha qiymatlari o'chiriladi. Davom etasizmi?": (
        "Поле «{0}» и все его значения будут удалены. Продолжить?", "The field \"{0}\" and all its values will be deleted. Continue?"),
    "\"{0}\" maydoni uchun sana noto'g'ri: '{1}' (masalan: 25.11.2026)": (
        "Неверная дата в поле «{0}»: '{1}' (например: 25.11.2026)", "Invalid date in field \"{0}\": '{1}' (e.g. 25.11.2026)"),
    "\"{0}\" maydoni uchun son noto'g'ri: '{1}'": ("Неверное число в поле «{0}»: '{1}'", "Invalid number in field \"{0}\": '{1}'"),

    # ---------- Active Directory / LDAP ----------
    "Active Directory / LDAP orqali kirish": ("Вход через Active Directory / LDAP", "Sign-in with Active Directory / LDAP"),
    "Xodimlar tizimga Windows (domen) login va paroli bilan kiradi. Mahalliy foydalanuvchilar (masalan, admin) avvalgidek o'z paroli bilan kiraveradi.": (
        "Сотрудники входят со своим логином и паролем Windows (домена). Локальные пользователи (например, admin) входят со своим паролем, как и раньше.",
        "Employees sign in with their Windows (domain) username and password. Local users (e.g. admin) keep signing in with their own password."),
    "AD/LDAP orqali kirishni yoqish": ("Включить вход через AD/LDAP", "Enable AD/LDAP sign-in"),
    "Server turi": ("Тип сервера", "Server type"),
    "Boshqa LDAP (OpenLDAP, FreeIPA...)": ("Другой LDAP (OpenLDAP, FreeIPA...)", "Other LDAP (OpenLDAP, FreeIPA...)"),
    "Server manzili": ("Адрес сервера", "Server address"),
    "ldaps:// (636-port) tavsiya etiladi. Bir nechta server — vergul bilan.": (
        "Рекомендуется ldaps:// (порт 636). Несколько серверов — через запятую.", "ldaps:// (port 636) is recommended. Several servers: separate with commas."),
    "Domen": ("Домен", "Domain"),
    "Foydalanuvchi login@domen ko'rinishida tekshiriladi (NetBIOS nomi ham bo'ladi: EXAMPLE).": (
        "Пользователь проверяется как login@домен (можно и NetBIOS-имя: EXAMPLE).", "Users are checked as login@domain (a NetBIOS name such as EXAMPLE also works)."),
    "Qidiruv bazasi (Base DN)": ("База поиска (Base DN)", "Search base (Base DN)"),
    "AD'da bo'sh qoldirish mumkin — domendan olinadi.": ("Для AD можно оставить пустым — берётся из домена.", "Can be left empty for AD — derived from the domain."),
    "Xizmat hisobi (Bind DN)": ("Служебная учётная запись (Bind DN)", "Service account (Bind DN)"),
    "Foydalanuvchini qidirish uchun. Bo'sh — anonim qidiruv.": ("Для поиска пользователя. Пусто — анонимный поиск.", "Used to look up users. Empty: anonymous search."),
    "Xizmat hisobi paroli": ("Пароль служебной учётной записи", "Service account password"),
    "Saqlangan (o'zgartirish uchun yangisini kiriting)": ("Сохранён (введите новый, чтобы изменить)", "Saved (enter a new one to change it)"),
    "Saqlangan parolni o'chirish": ("Удалить сохранённый пароль", "Remove the saved password"),
    "Ruxsat berilgan guruh (ixtiyoriy)": ("Разрешённая группа (необязательно)", "Allowed group (optional)"),
    "To'liq DN. Bo'sh bo'lsa — domendagi har qanday foydalanuvchi kira oladi.": (
        "Полный DN. Если пусто — может войти любой пользователь домена.", "Full DN. If empty, any user in the domain can sign in."),
    "Foydalanuvchi filtri (ixtiyoriy)": ("Фильтр пользователей (необязательно)", "User filter (optional)"),
    "Bo'sh — AD: sAMAccountName, LDAP: uid. {login} o'rniga kiritilgan login qo'yiladi.": (
        "Пусто — AD: sAMAccountName, LDAP: uid. Вместо {login} подставляется введённый логин.", "Empty: AD uses sAMAccountName, LDAP uses uid. {login} is replaced with the entered username."),
    "Birinchi kirganda foydalanuvchini avtomatik yaratish (huquqlarsiz — admin keyin beradi)": (
        "Создавать пользователя автоматически при первом входе (без прав — их выдаёт администратор)",
        "Create the user automatically on first sign-in (with no permissions; an admin grants them later)"),
    "ldap:// ulanishda StartTLS ishlatish": ("Использовать StartTLS для ldap://", "Use StartTLS for ldap://"),
    "Server sertifikatini tekshirish": ("Проверять сертификат сервера", "Verify the server certificate"),
    "Diqqat: ldap:// orqali parollar shifrlanmay yuboriladi. ldaps:// yoki StartTLS ishlating.": (
        "Внимание: через ldap:// пароли передаются без шифрования. Используйте ldaps:// или StartTLS.",
        "Warning: ldap:// sends passwords unencrypted. Use ldaps:// or StartTLS."),
    "Ulanishni tekshirish": ("Проверка подключения", "Test the connection"),
    "Yuqoridagi qiymatlar saqlanmasdan sinaladi. Login kiritilsa — shu foydalanuvchi bilan to'liq kirish tekshiriladi.": (
        "Значения выше проверяются без сохранения. Если указан логин — проверяется полный вход этим пользователем.",
        "The values above are tested without saving. If a username is given, a full sign-in with it is tested."),
    "Sinov logini": ("Тестовый логин", "Test username"),
    "Sinov paroli": ("Тестовый пароль", "Test password"),
    "Tekshirish": ("Проверить", "Test"),
    "Kirish manbasi": ("Способ входа", "Sign-in method"),
    "Tizim paroli": ("Пароль системы", "System password"),
    "Active Directory / LDAP": ("Active Directory / LDAP", "Active Directory / LDAP"),
    "Active Directory / LDAP orqali kiradi": ("Входит через Active Directory / LDAP", "Signs in with Active Directory / LDAP"),
    "AD'da login — domen hisobi nomi (sAMAccountName), masalan: karimov": (
        "Для AD логин — имя учётной записи домена (sAMAccountName), например: karimov", "For AD the username is the domain account name (sAMAccountName), e.g. karimov"),
    "Active Directory foydalanuvchisining paroli domenda o'zgartiriladi": (
        "Пароль пользователя Active Directory меняется в домене", "An Active Directory user's password is changed in the domain"),
    "O'z kirish manbangizni o'zgartira olmaysiz": ("Нельзя изменить собственный способ входа", "You can't change your own sign-in method"),
    "Foydalanuvchi yangilandi. Endi unga yangi parol o'rnating": ("Пользователь обновлён. Теперь задайте ему новый пароль", "User updated. Now set a new password for them"),
    "Domen serveriga ulanib bo'lmadi. Keyinroq urinib ko'ring yoki administratorga murojaat qiling.": (
        "Не удалось подключиться к серверу домена. Попробуйте позже или обратитесь к администратору.",
        "Couldn't reach the domain server. Try again later or contact the administrator."),
    "AD domeni kiritilmagan": ("Не указан домен AD", "The AD domain is not set"),
    "LDAP server manzili kiritilmagan": ("Не указан адрес LDAP-сервера", "The LDAP server address is not set"),
    "LDAP server manzili noto'g'ri: {0}": ("Неверный адрес LDAP-сервера: {0}", "Invalid LDAP server address: {0}"),
    "LDAP serverga ulanib bo'lmadi: {0}": ("Не удалось подключиться к LDAP-серверу: {0}", "Couldn't connect to the LDAP server: {0}"),
    "LDAP qidiruv xatosi: {0}": ("Ошибка поиска LDAP: {0}", "LDAP search error: {0}"),
    "StartTLS ishlamadi: {0}": ("StartTLS не сработал: {0}", "StartTLS failed: {0}"),
    "Qidiruv bazasi (Base DN) kiritilmagan": ("Не указана база поиска (Base DN)", "The search base (Base DN) is not set"),
    "Foydalanuvchi filtrida {login} bo'lishi kerak": ("Фильтр пользователей должен содержать {login}", "The user filter must contain {login}"),
    "Xizmat hisobi bilan bog'lanib bo'lmadi: {0}": ("Не удалось войти служебной учётной записью: {0}", "Couldn't bind with the service account: {0}"),
    "Serverga ulanildi, lekin bog'lanish rad etildi: {0}": ("Подключение есть, но вход отклонён: {0}", "Connected, but the bind was rejected: {0}"),
    "Serverga ulanish muvaffaqiyatli": ("Подключение к серверу успешно", "Connected to the server successfully"),
    "Ulanish bor, lekin login/parol noto'g'ri yoki foydalanuvchi guruhga a'zo emas": (
        "Подключение есть, но логин/пароль неверны или пользователь не состоит в группе",
        "Connected, but the username/password is wrong or the user is not in the group"),
    "Muvaffaqiyatli: {0} ({1}) kira oladi": ("Успешно: {0} ({1}) может войти", "Success: {0} ({1}) can sign in"),
    # ---------- Zaxira nusxalar ----------
    "Zaxira nusxalar": ("Резервные копии", "Backups"),
    "Zaxira nusxa": ("Резервная копия", "Backup"),
    "Hozir zaxira olish": ("Создать копию сейчас", "Back up now"),
    "Saqlangan zaxiralar": ("Сохранённые копии", "Saved backups"),
    "Papka:": ("Папка:", "Folder:"),
    "Hajmi": ("Размер", "Size"),
    "Fayl": ("Файл", "File"),
    "Qo'lda": ("Вручную", "Manual"),
    "Avtomatik": ("Автоматически", "Automatic"),
    "Tiklashdan oldin": ("Перед восстановлением", "Before restore"),
    "Yuklab olish": ("Скачать", "Download"),
    "Shu zaxiradan tiklash": ("Восстановить из этой копии", "Restore from this backup"),
    "Zaxira nusxani o'chirishni tasdiqlaysizmi?": ("Удалить резервную копию?", "Delete this backup?"),
    "Hozircha zaxira nusxa yo'q": ("Резервных копий пока нет", "No backups yet"),
    "Zaxirada barcha ma'lumotlar bor: xodimlar, qurilmalar, tarix, foydalanuvchilar (parol xeshlari bilan), huquqlar, sozlamalar va logotip. Faylni xavfsiz joyda saqlang.": (
        "В копии есть все данные: сотрудники, устройства, история, пользователи (с хешами паролей), права, настройки и логотип. Храните файл в надёжном месте.",
        "A backup holds all data: employees, devices, history, users (with password hashes), permissions, settings and the logo. Keep the file somewhere safe."),
    "Fayldan tiklash": ("Восстановить из файла", "Restore from a file"),
    "Boshqa kompyuterda yoki boshqa bazada (SQLite, PostgreSQL, MySQL) olingan zaxirani ham tiklash mumkin.": (
        "Можно восстановить и копию, созданную на другом компьютере или в другой базе (SQLite, PostgreSQL, MySQL).",
        "You can also restore a backup made on another computer or another database (SQLite, PostgreSQL, MySQL)."),
    "Zaxira fayli (.json.gz)": ("Файл копии (.json.gz)", "Backup file (.json.gz)"),
    "Ko'pi bilan {0} MB.": ("Не более {0} МБ.", "Up to {0} MB."),
    "Joriy ma'lumotlar zaxiradagi bilan to'liq almashtirilishini tushunaman": (
        "Я понимаю, что текущие данные будут полностью заменены данными из копии",
        "I understand that the current data will be fully replaced with the backup"),
    "Yuklash va tiklash": ("Загрузить и восстановить", "Upload and restore"),
    "Tiklashdan oldin joriy holatning zaxirasi avtomatik olinadi — kerak bo'lsa, unga qaytish mumkin.": (
        "Перед восстановлением автоматически создаётся копия текущего состояния — к нему можно вернуться.",
        "A backup of the current state is made automatically before restoring, so you can go back to it."),
    "Tiklangandan so'ng barcha foydalanuvchilar tizimdan chiqariladi va qaytadan kirishi kerak.": (
        "После восстановления все пользователи выходят из системы и должны войти заново.",
        "After a restore everyone is signed out and has to sign in again."),
    "Audit jurnali o'chirilmaydi: zaxiradagi yozuvlar joriy jurnalga qo'shiladi.": (
        "Журнал аудита не удаляется: записи из копии добавляются к текущему журналу.",
        "The audit log is not erased: entries from the backup are added to the current log."),
    "Avtomatik zaxira": ("Автоматическое резервное копирование", "Automatic backup"),
    "Server ishlab turgan bo'lsa, har kuni belgilangan soatdan keyin bitta zaxira olinadi. Kompyuter o'sha soatda o'chiq bo'lsa — yoqilgandan keyin olinadi.": (
        "Если сервер работает, каждый день после указанного часа создаётся одна копия. Если компьютер в это время выключен — после включения.",
        "While the server runs, one backup is made every day after the chosen hour. If the computer is off at that time, it is made once it is back on."),
    "Har kuni avtomatik zaxira olish": ("Ежедневное автоматическое копирование", "Back up automatically every day"),
    "Soat": ("Час", "Hour"),
    "Nechta avtomatik zaxira saqlansin": ("Сколько автоматических копий хранить", "Automatic backups to keep"),
    "Eskilari o'chiriladi. Qo'lda olingan zaxiralar o'chirilmaydi.": (
        "Старые удаляются. Копии, созданные вручную, не удаляются.", "Older ones are deleted. Manual backups are never deleted."),
    "Audit jurnali saqlanadigan muddat (kun)": ("Срок хранения журнала аудита (дней)", "Keep the audit log for (days)"),
    "0 — cheksiz (hech narsa o'chirilmaydi).": ("0 — бессрочно (ничего не удаляется).", "0 means forever (nothing is deleted)."),
    "Baza {0} holatiga qaytariladi. Hozirgi ma'lumotlar almashtiriladi (oldin ularning zaxirasi olinadi). Davom etasizmi?": (
        "База будет возвращена к состоянию на {0}. Текущие данные будут заменены (перед этим создаётся их копия). Продолжить?",
        "The database will be returned to its state of {0}. Current data will be replaced (a backup of it is made first). Continue?"),
    "Baza tanlangan fayldagi holatga qaytariladi. Hozirgi ma'lumotlar almashtiriladi (oldin ularning zaxirasi olinadi). Davom etasizmi?": (
        "База будет возвращена к состоянию из выбранного файла. Текущие данные будут заменены (перед этим создаётся их копия). Продолжить?",
        "The database will be returned to the state in the chosen file. Current data will be replaced (a backup of it is made first). Continue?"),
    "Baza zaxira nusxadan tiklandi. Qaytadan tizimga kiring.": (
        "База восстановлена из резервной копии. Войдите заново.", "The database was restored from a backup. Please sign in again."),
    "Zaxira nusxa olindi: {0}": ("Резервная копия создана: {0}", "Backup created: {0}"),
    "Zaxira nusxa o'chirildi": ("Резервная копия удалена", "Backup deleted"),
    "Tiklashni tasdiqlang": ("Подтвердите восстановление", "Please confirm the restore"),
    "Xatolik: {0}": ("Ошибка: {0}", "Error: {0}"),
    "Zaxira fayli topilmadi": ("Файл копии не найден", "Backup file not found"),
    "Bu fayl IT Qurilmalar zaxira nusxasi emas": ("Этот файл не является резервной копией IT-устройств", "This file is not an IT Equipment backup"),
    "Zaxira tizimning yangiroq versiyasida olingan. Avval tizimni yangilang.": (
        "Копия создана в более новой версии системы. Сначала обновите систему.",
        "The backup was made by a newer version of the system. Update the system first."),
    "Zaxira fayli buzilgan": ("Файл копии повреждён", "The backup file is damaged"),
    "Zaxira fayli to'liq emas (oxiri yo'q)": ("Файл копии неполный (нет окончания)", "The backup file is incomplete (its end is missing)"),
    "Zaxirada foydalanuvchilar yo'q": ("В копии нет пользователей", "The backup has no users"),
    "Fayl juda katta": ("Файл слишком большой", "The file is too large"),
    # ---------- Audit jurnali ----------
    "Audit jurnali": ("Журнал аудита", "Audit log"),
    "Kim, qachon va nimani o'zgartirgani: eski va yangi qiymatlar bilan. Jurnalni hech kim (admin ham) tizim orqali tahrirlay olmaydi.": (
        "Кто, когда и что изменил — со старыми и новыми значениями. Журнал никто (даже админ) не может редактировать через систему.",
        "Who changed what and when, with old and new values. Nobody (not even an admin) can edit the log through the system."),
    "Faqat:": ("Только:", "Only:"),
    "Hammasini ko'rsatish": ("Показать все", "Show all"),
    "IP manzil": ("IP-адрес", "IP address"),
    "Obyekt": ("Объект", "Object"),
    "O'zgarishlar": ("Изменения", "Changes"),
    "Shu obyekt tarixi": ("История этого объекта", "History of this object"),
    "Hozircha yozuvlar yo'q": ("Записей пока нет", "No entries yet"),
    "O'zgarishlar jurnali": ("Журнал изменений", "Change log"),
    "Tizim": ("Система", "System"),
    "Mahalliy": ("Локальный", "Local"),
    "O'zgartirish": ("Изменение", "Change"),
    "Berish": ("Выдача", "Issue"),
    "Hisobdan tiklash": ("Возврат из списания", "Restore from write-off"),
    "Tarixga yozuv": ("Запись в историю", "History entry"),
    "Tarixni tahrirlash": ("Правка истории", "History edit"),
    "Tarixdan o'chirish": ("Удаление из истории", "History deletion"),
    "Huquqlarni o'zgartirish": ("Изменение прав", "Permission change"),
    "Tizimga kirish": ("Вход в систему", "Sign-in"),
    "Muvaffaqiyatsiz kirish": ("Неудачный вход", "Failed sign-in"),
    "Tizimdan chiqish": ("Выход из системы", "Sign-out"),
    "Zaxira nusxa olish": ("Создание копии", "Backup"),
    "Bazani zaxiradan tiklash": ("Восстановление из копии", "Restore from backup"),
    "Zaxirani o'chirish": ("Удаление копии", "Backup deletion"),
    "Zaxirani yuklab olish": ("Скачивание копии", "Backup download"),
    "Qurilma": ("Устройство", "Device"),
    "Qo'shimcha maydon": ("Дополнительное поле", "Custom field"),
    "Qurilma turi": ("Тип устройства", "Device type"),
    "Tiklashdan oldingi zaxira": ("Копия перед восстановлением", "Backup before restore"),
    "cheksiz": ("бессрочно", "forever"),
    # ---------- Xavfsizlik ----------
    "Xavfsizlik": ("Безопасность", "Security"),
    "Profil": ("Профиль", "Profile"),
    "Profil va xavfsizlik": ("Профиль и безопасность", "Profile and security"),
    "Xavfsizlik tekshiruvidan o'tmadi": ("Проверка безопасности не пройдена", "Security check failed"),
    "So'rov boshqa saytdan yuborilgan yoki sahifa eskirgan (masalan, qayta kirganingizdan keyin).": (
        "Запрос отправлен с другого сайта или страница устарела (например, после повторного входа).",
        "The request came from another site or the page is out of date (for example, after you signed in again)."),
    "Sahifani yangilab, amalni qaytadan bajaring.": ("Обновите страницу и повторите действие.", "Reload the page and try again."),
    # Parol talablari
    "Parol talablari": ("Требования к паролю", "Password requirements"),
    "Parol talablari va ikki bosqichli kirish. Yangi talablar parol keyingi marta o'rnatilganda qo'llanadi (Active Directory foydalanuvchilariga taalluqli emas).": (
        "Требования к паролю и двухэтапный вход. Новые требования применяются при следующей смене пароля (не касаются пользователей Active Directory).",
        "Password requirements and two-step sign-in. New requirements apply the next time a password is set (not to Active Directory users)."),
    "Parolning eng kam uzunligi": ("Минимальная длина пароля", "Minimum password length"),
    "Parol amal qilish muddati (kun)": ("Срок действия пароля (дней)", "Password expires after (days)"),
    "Muddat o'tgach, kirgandan so'ng yangi parol so'raladi. 0 — muddatsiz.": (
        "По истечении срока после входа будет запрошен новый пароль. 0 — бессрочно.",
        "After this period a new password is required after sign-in. 0 means never."),
    "Harf va raqam bo'lishi shart": ("Обязательны буквы и цифры", "Must contain letters and digits"),
    "Katta va kichik harf bo'lishi shart": ("Обязательны заглавные и строчные буквы", "Must contain upper and lower case letters"),
    "Maxsus belgi bo'lishi shart": ("Обязателен спецсимвол", "Must contain a special character"),
    "Talabga mos bo'lmagan parolni kirishda almashtirish": (
        "Требовать смену пароля, не отвечающего требованиям, при входе", "Require a password change at sign-in if it doesn't meet the requirements"),
    "Oxirgi belgi yoqilsa, eski oddiy parol bilan kirgan foydalanuvchidan darhol yangi parol so'raladi. Login, juda oddiy parollar (12345678, password...) har doim rad etiladi.": (
        "Если включить последний пункт, у пользователя со старым простым паролем сразу после входа будет запрошен новый. Логин и слишком простые пароли (12345678, password...) не принимаются никогда.",
        "With the last option on, a user who signs in with an old weak password is asked for a new one right away. The login itself and very common passwords (12345678, password...) are always rejected."),
    "Kamida {0} belgi": ("Минимум {0} символов", "At least {0} characters"),
    "harf va raqam": ("буквы и цифры", "letters and digits"),
    "katta va kichik harf": ("заглавные и строчные буквы", "upper and lower case"),
    "maxsus belgi": ("спецсимвол", "a special character"),
    "muddatsiz": ("бессрочно", "never"),
    "Parol kamida {0} belgidan iborat bo'lishi kerak": ("Пароль должен содержать не менее {0} символов", "The password must be at least {0} characters long"),
    "Parol {0} belgidan oshmasligi kerak": ("Пароль не должен превышать {0} символов", "The password must be at most {0} characters long"),
    "Parolda harf ham, raqam ham bo'lishi kerak": ("Пароль должен содержать и буквы, и цифры", "The password must contain both letters and digits"),
    "Parolda katta va kichik harflar bo'lishi kerak": ("Пароль должен содержать заглавные и строчные буквы", "The password must contain upper and lower case letters"),
    "Parolda kamida bitta maxsus belgi bo'lishi kerak (masalan, ! @ # -)": (
        "Пароль должен содержать хотя бы один спецсимвол (например, ! @ # -)", "The password must contain at least one special character (for example ! @ # -)"),
    "Parolda login bo'lmasligi kerak": ("Пароль не должен содержать логин", "The password must not contain the login"),
    "Bu parol juda oddiy — boshqasini tanlang": ("Этот пароль слишком простой — выберите другой", "This password is too common, choose another one"),
    "Birinchi kirishda parolni almashtirsin": ("Сменить пароль при первом входе", "Change password at first sign-in"),
    "Keyingi kirishda parolni almashtirsin": ("Сменить пароль при следующем входе", "Change password at next sign-in"),
    "Keyingi kirishda parolni almashtiradi": ("Сменит пароль при следующем входе", "Will change the password at next sign-in"),
    "Keyingi kirishda parolni almashtirish": ("Смена пароля при следующем входе", "Change password at next sign-in"),
    "Foydalanuvchining ochiq sessiyalari yopiladi.": ("Открытые сеансы пользователя будут закрыты.", "The user's open sessions will be closed."),
    # Profil
    "Parolni almashtirish": ("Смена пароля", "Change password"),
    "Talab:": ("Требование:", "Requirement:"),
    "Parol har {0} kunda almashtirilishi kerak.": ("Пароль нужно менять каждые {0} дней.", "The password must be changed every {0} days."),
    "Joriy parol": ("Текущий пароль", "Current password"),
    "Yangi parol": ("Новый пароль", "New password"),
    "Yangi parolni takrorlang": ("Повторите новый пароль", "Repeat the new password"),
    "Joriy parol noto'g'ri": ("Текущий пароль неверен", "The current password is wrong"),
    "Yangi parol va tasdiq bir xil emas": ("Новый пароль и подтверждение не совпадают", "The new password and its confirmation don't match"),
    "Yangi parol eskisidan farq qilishi kerak": ("Новый пароль должен отличаться от старого", "The new password must differ from the old one"),
    "Parol almashtirildi. Boshqa qurilmalardagi sessiyalar yopildi.": (
        "Пароль изменён. Сеансы на других устройствах закрыты.", "Password changed. Sessions on other devices were closed."),
    "Parolingiz muddati tugagan.": ("Срок действия вашего пароля истёк.", "Your password has expired."),
    "Administrator parolingizni almashtirishni talab qildi.": ("Администратор потребовал сменить пароль.", "The administrator asked you to change your password."),
    "Davom etish uchun yangi parol o'rnating.": ("Чтобы продолжить, установите новый пароль.", "Set a new password to continue."),
    "Siz Windows (domen) hisobingiz bilan kirasiz — parol domenda o'zgartiriladi (Ctrl+Alt+Del → Parolni o'zgartirish).": (
        "Вы входите с учётной записью Windows (домена) — пароль меняется в домене (Ctrl+Alt+Del → Изменить пароль).",
        "You sign in with your Windows (domain) account, so the password is changed in the domain (Ctrl+Alt+Del → Change a password)."),
    "Sessiyalar": ("Сеансы", "Sessions"),
    "Boshqa kompyuter yoki telefonda tizimdan chiqish esdan chiqqan bo'lsa — ulardagi barcha sessiyalarni yoping. Shu brauzer tizimda qoladi.": (
        "Если вы забыли выйти на другом компьютере или телефоне — закройте все сеансы на них. Этот браузер останется в системе.",
        "If you forgot to sign out on another computer or phone, close all sessions there. This browser stays signed in."),
    "Boshqa qurilmalardagi sessiyalarni yopish": ("Закрыть сеансы на других устройствах", "Sign out other devices"),
    "Boshqa qurilmalardagi sessiyalar yopildi": ("Сеансы на других устройствах закрыты", "Other devices were signed out"),
    # Ikki bosqichli kirish
    "Ikki bosqichli kirish": ("Двухэтапный вход", "Two-step sign-in"),
    "Ikkinchi bosqich": ("Второй этап", "Second step"),
    "Adminlar uchun majburiy": ("Обязательно для админов", "Required for admins"),
    "Hamma uchun majburiy": ("Обязательно для всех", "Required for everyone"),
    "Har kim o'zi yoqadi: Profil → Ikki bosqichli kirish. Majburiy bo'lsa, yoqmagan foydalanuvchi kirgandan so'ng avval uni sozlaydi (siz ham).": (
        "Каждый включает сам: Профиль → Двухэтапный вход. Если обязательно, пользователь без него после входа сначала настраивает его (вы тоже).",
        "Everyone turns it on themselves: Profile → Two-step sign-in. When required, a user without it must set it up right after signing in (you too)."),
    "Paroldan tashqari telefondagi ilova (Google Authenticator, Microsoft Authenticator, Aegis va h.k.) bergan 6 xonali kod so'raladi. Parol boshqalarga ma'lum bo'lib qolsa ham hisobingizga kira olishmaydi.": (
        "Кроме пароля запрашивается 6-значный код из приложения на телефоне (Google Authenticator, Microsoft Authenticator, Aegis и др.). Даже зная пароль, другие не смогут войти.",
        "Besides the password, a 6-digit code from an app on your phone (Google Authenticator, Microsoft Authenticator, Aegis, etc.) is required. Others can't sign in even if they learn your password."),
    "Yoqilgan": ("Включён", "On"),
    "O'chiq": ("Выключен", "Off"),
    "Yoqish": ("Включить", "Turn on"),
    "Qolgan zaxira kodlar: {0} ta.": ("Осталось резервных кодов: {0}.", "Backup codes left: {0}."),
    "Yangi kodlar yarating.": ("Создайте новые коды.", "Create new codes."),
    "Ilovadagi joriy kod (yoki zaxira kod)": ("Текущий код из приложения (или резервный код)", "Current code from the app (or a backup code)"),
    "Yangi zaxira kodlar": ("Новые резервные коды", "New backup codes"),
    "Ikki bosqichli kirishni o'chirasizmi?": ("Отключить двухэтапный вход?", "Turn off two-step sign-in?"),
    "Siz uchun ikki bosqichli kirish majburiy — uni o'chirib bo'lmaydi. Telefon almashganda administrator uni bekor qilib beradi.": (
        "Для вас двухэтапный вход обязателен — его нельзя отключить. При смене телефона администратор может его сбросить.",
        "Two-step sign-in is required for you and can't be turned off. If you change phones, the administrator can reset it."),
    "Siz uchun ikki bosqichli kirish majburiy. Davom etish uchun uni yoqing.": (
        "Для вас двухэтапный вход обязателен. Включите его, чтобы продолжить.", "Two-step sign-in is required for you. Turn it on to continue."),
    "Ikki bosqichli kirishni yoqish": ("Включение двухэтапного входа", "Turn on two-step sign-in"),
    "Telefoningizga autentifikator ilovasini o'rnating: Google Authenticator, Microsoft Authenticator, Aegis yoki 2FAS.": (
        "Установите на телефон приложение-аутентификатор: Google Authenticator, Microsoft Authenticator, Aegis или 2FAS.",
        "Install an authenticator app on your phone: Google Authenticator, Microsoft Authenticator, Aegis or 2FAS."),
    "Ilovada \"+\" ni bosib, quyidagi QR kodni skanerlang.": (
        "В приложении нажмите «+» и отсканируйте QR-код ниже.", "In the app tap \"+\" and scan the QR code below."),
    "QR kodni skanerlab bo'lmasa, kalitni qo'lda kiriting:": ("Если QR-код не сканируется, введите ключ вручную:", "If you can't scan the QR code, enter the key manually:"),
    "Turi: vaqtga asoslangan (TOTP), 6 raqam, 30 soniya.": ("Тип: по времени (TOTP), 6 цифр, 30 секунд.", "Type: time-based (TOTP), 6 digits, 30 seconds."),
    "Ilova ko'rsatgan 6 xonali kodni kiriting:": ("Введите 6-значный код из приложения:", "Enter the 6-digit code shown in the app:"),
    "Tasdiqlash va yoqish": ("Подтвердить и включить", "Confirm and turn on"),
    "Kod noto'g'ri. Telefondagi soat to'g'riligini tekshiring": (
        "Неверный код. Проверьте, что время на телефоне точное", "Wrong code. Check that the time on your phone is correct"),
    "Sozlash vaqti tugadi. Qaytadan boshlang": ("Время настройки истекло. Начните заново", "Setup timed out. Please start again"),
    "Zaxira kodlar": ("Резервные коды", "Backup codes"),
    "Ikki bosqichli kirish yoqildi.": ("Двухэтапный вход включён.", "Two-step sign-in is on."),
    "Yangi zaxira kodlar yaratildi. Eski kodlar endi ishlamaydi.": (
        "Созданы новые резервные коды. Старые больше не действуют.", "New backup codes were created. The old ones no longer work."),
    "Bu kodlarni hozir saqlab qo'ying": ("Сохраните эти коды сейчас", "Save these codes now"),
    "Telefon yo'qolsa yoki ishlamasa, kod o'rniga shulardan birini kiritasiz. Har bir kod bir marta ishlaydi. Kodlar boshqa ko'rsatilmaydi.": (
        "Если телефон потерян или не работает, введите один из этих кодов вместо кода из приложения. Каждый код действует один раз. Больше они показаны не будут.",
        "If your phone is lost or not working, enter one of these instead of the app code. Each code works once. They won't be shown again."),
    "Nusxa olish": ("Копировать", "Copy"),
    "Nusxa olindi": ("Скопировано", "Copied"),
    "Saqladim, davom etish": ("Сохранил, продолжить", "Saved, continue"),
    "{0} uchun telefondagi ilovada ko'rsatilgan 6 xonali kodni kiriting": (
        "Введите 6-значный код из приложения на телефоне для {0}", "Enter the 6-digit code from the app on your phone for {0}"),
    "Tasdiqlash kodi": ("Код подтверждения", "Verification code"),
    "Telefon yo'qmi? Saqlab qo'ygan zaxira kodlaringizdan birini kiriting (masalan, abcde-fghjk).": (
        "Нет телефона? Введите один из сохранённых резервных кодов (например, abcde-fghjk).",
        "No phone? Enter one of the backup codes you saved (for example abcde-fghjk)."),
    "Tasdiqlash": ("Подтвердить", "Verify"),
    "Boshqa hisob bilan kirish": ("Войти под другой учётной записью", "Sign in with another account"),
    "Kod noto'g'ri yoki eskirgan": ("Код неверен или устарел", "The code is wrong or expired"),
    "Vaqt tugadi. Qaytadan kiring": ("Время истекло. Войдите заново", "Time is up. Please sign in again"),
    "Ikki bosqichli kirish o'chirildi": ("Двухэтапный вход отключён", "Two-step sign-in was turned off"),
    "Ikki bosqichli kirish siz uchun majburiy — uni o'chirib bo'lmaydi": (
        "Для вас двухэтапный вход обязателен — его нельзя отключить", "Two-step sign-in is required for you and can't be turned off"),
    "Ikki bosqichli kirish yoqilgan": ("Двухэтапный вход включён", "Two-step sign-in is on"),
    "Ikki bosqichli kirishni bekor qilish": ("Сбросить двухэтапный вход", "Reset two-step sign-in"),
    "Ikki bosqichli kirish bekor qilindi": ("Двухэтапный вход сброшен", "Two-step sign-in was reset"),
    "\"{0}\" uchun ikki bosqichli kirish bekor qilinsinmi? U keyingi kirishda faqat parol bilan kiradi va kerak bo'lsa qaytadan sozlaydi.": (
        "Сбросить двухэтапный вход для «{0}»? В следующий раз он войдёт только по паролю и при необходимости настроит его заново.",
        "Reset two-step sign-in for \"{0}\"? Next time they sign in with just the password and can set it up again."),
    "O'zingiznikini profil sahifasida o'zgartiring": ("Свой меняйте на странице профиля", "Change your own on the profile page"),
    "Ilova kodi": ("Код приложения", "App code"),
    "Zaxira kod": ("Резервный код", "Backup code"),
    "Noto'g'ri kod": ("Неверный код", "Wrong code"),
    "Yangi zaxira kodlar yaratildi": ("Созданы новые резервные коды", "New backup codes created"),
    # ---------- Inventarizatsiya ----------
    "Inventarizatsiya": ("Инвентаризация", "Inventory check"),
    "Yangi inventarizatsiya": ("Новая инвентаризация", "New inventory check"),
    "Barcha inventarizatsiyalar": ("Все инвентаризации", "All inventory checks"),
    "Inventarizatsiya {0}": ("Инвентаризация {0}", "Inventory check {0}"),
    "Qurilmalar joyida borligini tekshirish: ro'yxat tuziladi, so'ng QR yorliq, inventar yoki seria raqami skanerlanadi. Oxirida qaysi qurilma topilmagani ko'rinadi.": (
        "Проверка наличия устройств на месте: составляется список, затем сканируются QR-наклейки, инвентарные или серийные номера. В конце видно, какие устройства не найдены.",
        "Check that devices are where they should be: a list is made, then QR labels, inventory or serial numbers are scanned. At the end you see which devices were not found."),
    "Davom etmoqda": ("Идёт", "In progress"),
    "Yakunlangan": ("Завершена", "Finished"),
    "Boshlash": ("Начать", "Start"),
    "Boshlash va yakunlash": ("Начало и завершение", "Start and finish"),
    "Kim skanerlaydi": ("Кто сканирует", "Who scans"),
    "Kim skanerlaydi:": ("Кто сканирует:", "Who scans:"),
    "skanerlash huquqi borlarning hammasi": ("все, у кого есть право сканирования", "everyone with the scan permission"),
    "(hech kim tanlanmasa — skanerlash huquqi borlarning hammasi)": (
        "(если никто не выбран — все, у кого есть право сканирования)", "(nobody selected means everyone with the scan permission)"),
    "Hech kim tanlanmasa — skanerlash huquqi borlarning hammasi skanerlaydi. Adminlar har doim skanerlay oladi.": (
        "Если никто не выбран — сканируют все, у кого есть право. Администраторы могут сканировать всегда.",
        "If nobody is selected, everyone with the scan permission can scan. Admins can always scan."),
    "Oddiy foydalanuvchilarga skanerlash uchun Admin panel → Huquqlar → Inventarizatsiya → \"Skanerlash\" ni bering.": (
        "Чтобы обычные пользователи могли сканировать, выдайте им Админ-панель → Права → Инвентаризация → «Сканирование».",
        "To let regular users scan, give them Admin panel → Permissions → Inventory check → \"Scan\"."),
    "Ishtirokchilar saqlandi": ("Участники сохранены", "Participants saved"),
    "Qidirish: login, ism, tabel, telefon, izoh": ("Поиск: логин, имя, табель, телефон, примечание", "Search: login, name, ID, phone, note"),
    "Faqat tanlanganlar": ("Только выбранные", "Selected only"),
    "Ko'rinayotganlarni belgilash": ("Отметить видимых", "Select shown"),
    "Tozalash": ("Очистить", "Clear"),
    "va yana {0} ta": ("и ещё {0}", "and {0} more"),
    "Yig'ish": ("Свернуть", "Collapse"),
    "Ochish": ("Развернуть", "Expand"),
    "INV QR (inventar raqami)": ("INV QR (инвентарный номер)", "INV QR (inventory number)"),
    "Kichik QR ichida faqat inventar raqami bo'ladi — boshqa tizimlar va skanerlar uchun": (
        "В маленьком QR только инвентарный номер — для других систем и сканеров",
        "The small QR holds only the inventory number, for other systems and scanners"),
    "Faqat inventar raqami": ("Только инвентарный номер", "Inventory number only"),
    "Tanlangan:": ("Выбрано:", "Selected:"),
    "ko'rsatilmoqda: {0}": ("показано: {0}", "shown: {0}"),
    "Hech kim topilmadi": ("Никто не найден", "Nobody found"),
    "Adminlar ro'yxatda yo'q — ular har doim skanerlay oladi.": (
        "Администраторов нет в списке — они могут сканировать всегда.", "Admins aren't listed: they can always scan."),
    "Skanerlash huquqi bor oddiy foydalanuvchi yo'q (adminlar har doim skanerlay oladi). Huquq berish: Admin panel → Huquqlar → Inventarizatsiya → \"Skanerlash\".": (
        "Нет обычных пользователей с правом сканирования (администраторы могут всегда). Выдать право: Админ-панель → Права → Инвентаризация → «Сканирование».",
        "No regular users have the scan permission (admins can always scan). To grant it: Admin panel → Permissions → Inventory check → \"Scan\"."),
    "\"Ko'rish\" = natijalar va hisobot, \"Boshlash va yakunlash\" = yangisini boshlash, ishtirokchilarni tanlash, yakunlash va qayta ochish, \"Skanerlash\" = qurilmalarni topildi deb belgilash (ishtirokchilar tanlangan bo'lsa — faqat ular), \"O'chirish\" = inventarizatsiyani o'chirish.": (
        "«Просмотр» = результаты и отчёт, «Начало и завершение» = начать новую, выбрать участников, завершить и открыть снова, «Сканирование» = отмечать устройства найденными (если участники выбраны — только они), «Удаление» = удалить инвентаризацию.",
        "\"View\" = results and report, \"Start and finish\" = start a new one, choose participants, finish and reopen, \"Scan\" = mark devices as found (only the participants, if any are chosen), \"Delete\" = delete the check."),
    "Skanerlash": ("Сканирование", "Scan"),
    "Natijalar": ("Результаты", "Results"),
    "Boshlangan": ("Начата", "Started"),
    "Boshlangan:": ("Начата:", "Started:"),
    "Yakunlangan:": ("Завершена:", "Finished:"),
    "Kutilgan": ("Ожидалось", "Expected"),
    "Kutilgan qurilmalar": ("Ожидаемые устройства", "Expected devices"),
    "Topildi": ("Найдено", "Found"),
    "topildi": ("найдено", "found"),
    "Hali topilmagan": ("Ещё не найдено", "Not found yet"),
    "Kutilmoqda": ("Ожидается", "Pending"),
    "Ro'yxatda yo'q edi": ("Не было в списке", "Not on the list"),
    "Ro'yxatda yo'q edi:": ("Не было в списке:", "Not on the list:"),
    "Ro'yxatda yo'q edi — qo'shildi": ("Не было в списке — добавлено", "Not on the list — added"),
    "Hisobdan chiqarilgan qurilma topildi — qo'shildi": ("Найдено списанное устройство — добавлено", "A written-off device was found — added"),
    "Ro'yxatdagi qurilmalar": ("Устройства в списке", "Devices on the list"),
    "Ro'yxatda bor, skanerlanmagan": ("Есть в списке, не отсканировано", "On the list, not scanned"),
    "Skanerlandi, lekin kutilmagan": ("Отсканировано, но не ожидалось", "Scanned but not expected"),
    "Ro'yxat": ("Список", "List"),
    "Qoldi:": ("Осталось:", "Left:"),
    "Kim boshladi": ("Кто начал", "Started by"),
    "Hali inventarizatsiya o'tkazilmagan": ("Инвентаризаций ещё не было", "No inventory checks yet"),
    "Nomi *": ("Название *", "Name *"),
    "Qaysi qurilmalar": ("Какие устройства", "Which devices"),
    "Hisobdagi barcha qurilmalar": ("Все устройства на учёте", "All devices on record"),
    "Faqat xodimlardagi (berilgan)": ("Только у сотрудников (выданные)", "Only those with employees (issued)"),
    "Faqat omborda turgan (qaytarilgan)": ("Только на складе (возвращённые)", "Only those in storage (returned)"),
    "Bo'lim": ("Отдел", "Department"),
    "Bo'lim:": ("Отдел:", "Department:"),
    "Barcha bo'limlar": ("Все отделы", "All departments"),
    "Bo'lim tanlansa — faqat shu bo'lim xodimlaridagi qurilmalar.": (
        "Если выбран отдел — только устройства у сотрудников этого отдела.", "If a department is chosen, only devices held by its employees."),
    "Turlari": ("Типы", "Types"),
    "(hech biri tanlanmasa — hammasi)": ("(если ничего не выбрано — все)", "(none selected means all)"),
    "Hisobdan chiqarilgan qurilmalar ro'yxatga kirmaydi. Boshlangandan keyin qo'shilgan yoki ro'yxatda bo'lmagan qurilma skanerlansa, \"ro'yxatda yo'q edi\" deb alohida ko'rsatiladi.": (
        "Списанные устройства в список не входят. Если отсканировано устройство, добавленное после начала или не входящее в список, оно показывается отдельно как «не было в списке».",
        "Written-off devices are not included. A scanned device that was added later or isn't on the list is shown separately as \"not on the list\"."),
    "Kimda edi": ("У кого было", "Held by"),
    "Omborda": ("На складе", "In storage"),
    "Topilgan vaqti": ("Время нахождения", "Found at"),
    "Kim topdi": ("Кто нашёл", "Found by"),
    "Joy": ("Место", "Location"),
    "Belgini bekor qilish": ("Отменить отметку", "Undo the mark"),
    "Belgini bekor qilasizmi?": ("Отменить отметку?", "Undo the mark?"),
    "Yakunlash": ("Завершить", "Finish"),
    "Qayta ochish": ("Открыть снова", "Reopen"),
    "Inventarizatsiyani yakunlaysizmi? Topilmagan {0} ta qurilma hisobotda “topilmadi” bo'lib qoladi.": (
        "Завершить инвентаризацию? {0} ненайденных устройств останутся в отчёте как «не найдено».",
        "Finish the inventory check? {0} devices not found stay in the report as \"not found\"."),
    "Inventarizatsiya va uning natijalari o'chirilsinmi? Buni qaytarib bo'lmaydi.": (
        "Удалить инвентаризацию и её результаты? Это нельзя отменить.", "Delete the inventory check and its results? This can't be undone."),
    "Inventarizatsiyani yakunlash": ("Завершение инвентаризации", "Inventory check finished"),
    "Inventarizatsiyani qayta ochish": ("Повторное открытие инвентаризации", "Inventory check reopened"),
    "Inventarizatsiya yakunlangan": ("Инвентаризация завершена", "The inventory check is finished"),
    "Inventarizatsiya yakunlandi": ("Инвентаризация завершена", "Inventory check finished"),
    "Inventarizatsiya qayta ochildi": ("Инвентаризация открыта снова", "Inventory check reopened"),
    "Inventarizatsiya o'chirildi": ("Инвентаризация удалена", "Inventory check deleted"),
    "Avvalgi inventarizatsiya hali yakunlanmagan": ("Предыдущая инвентаризация ещё не завершена", "The previous inventory check isn't finished yet"),
    "Nomini kiriting": ("Введите название", "Enter a name"),
    "Topildi deb belgilandi": ("Отмечено как найденное", "Marked as found"),
    "Avval belgilangan": ("Уже отмечено ранее", "Already marked"),
    "Avval belgilangan: {0} ({1})": ("Уже отмечено: {0} ({1})", "Already marked: {0} ({1})"),
    "Yozuv topilmadi": ("Запись не найдена", "Entry not found"),
    "Belgi bekor qilindi": ("Отметка отменена", "Mark undone"),
    "Bunday qurilma topilmadi: {0}": ("Устройство не найдено: {0}", "No such device: {0}"),
    "Topilgan: {0}, {1}": ("Найдено: {0}, {1}", "Found: {0}, {1}"),
    "Bu qurilma inventarizatsiya ro'yxatida yo'q. Belgilasangiz, \"ro'yxatda yo'q edi\" deb yoziladi.": (
        "Этого устройства нет в списке инвентаризации. Если отметить, оно запишется как «не было в списке».",
        "This device isn't on the inventory list. If you mark it, it is recorded as \"not on the list\"."),
    "Joy (ixtiyoriy): xona, qavat": ("Место (необязательно): кабинет, этаж", "Location (optional): room, floor"),
    "QR, inventar yoki seria raqami": ("QR, инвентарный или серийный номер", "QR, inventory or serial number"),
    "Belgilash": ("Отметить", "Mark"),
    "Kamera": ("Камера", "Camera"),
    "USB yoki Bluetooth skaner shu maydonga yozadi va Enter bosadi. Qo'lda ham kiritish mumkin.": (
        "USB- или Bluetooth-сканер вводит код в это поле и нажимает Enter. Можно ввести и вручную.",
        "A USB or Bluetooth scanner types into this field and presses Enter. You can also type by hand."),
    "Oxirgi topilganlar": ("Последние найденные", "Recently found"),
    "Hali hech narsa skanerlanmagan": ("Ещё ничего не отсканировано", "Nothing scanned yet"),
    "Server bilan aloqa yo'q. Qaytadan urinib ko'ring.": ("Нет связи с сервером. Попробуйте ещё раз.", "No connection to the server. Please try again."),
    "Kamera faqat HTTPS orqali ishlaydi. Telefonning oddiy kamerasi bilan QR yorliqni skanerlang — qurilma kartasi ochiladi, unda \"Topildi\" tugmasi bor.": (
        "Камера работает только через HTTPS. Отсканируйте QR-наклейку обычной камерой телефона — откроется карточка устройства с кнопкой «Найдено».",
        "The camera works only over HTTPS. Scan the QR label with the phone's regular camera: the device card opens with a \"Found\" button."),
    "Bu brauzerda kamera orqali skanerlash yo'q. Telefonning oddiy kamerasi bilan QR yorliqni skanerlang — qurilma kartasi ochiladi, unda \"Topildi\" tugmasi bor.": (
        "В этом браузере нет сканирования камерой. Отсканируйте QR-наклейку обычной камерой телефона — откроется карточка устройства с кнопкой «Найдено».",
        "This browser can't scan with the camera. Scan the QR label with the phone's regular camera: the device card opens with a \"Found\" button."),
    "Kameraga ruxsat berilmadi yoki kamera topilmadi": ("Нет доступа к камере или камера не найдена", "Camera permission denied or no camera found"),
}

# Tez qidirish uchun: til -> {uz: tarjima}
_IDX = {"ru": 0, "en": 1}
_DICTS = {lang: {k: v[i] for k, v in _T.items()} for lang, i in _IDX.items()}

# {0} li shablon kalitlar uchun regex (dinamik xabarlarni tarjima qilish)
_PATTERNS = []
for _key in _T:
    if "{0}" in _key:
        parts = re.split(r"(\{\d\})", _key)
        rx = "".join("(.+?)" if re.fullmatch(r"\{\d\}", p) else re.escape(p) for p in parts)
        _PATTERNS.append((re.compile("^" + rx + "$", re.S), _key))


def normalize_lang(code: str | None) -> str:
    return code if code in LANGS else DEFAULT_LANG


def get_lang(request) -> str:
    """So'rov uchun til: cookie -> standart (uz)."""
    return normalize_lang(request.cookies.get(LANG_COOKIE))


def translate(lang: str, text, *args) -> str:
    """Matnni tarjima qiladi. args berilsa — {0}, {1} o'rniga qo'yiladi."""
    if text is None:
        return ""
    text = str(text)
    if lang == DEFAULT_LANG or lang not in _DICTS:
        out = text
    else:
        d = _DICTS[lang]
        out = d.get(text)
        if out is None:
            # Dinamik xabar (masalan, server flash xabari): shablon bo'yicha moslash
            out = text
            if not args:
                for rx, key in _PATTERNS:
                    m = rx.match(text)
                    if m:
                        out = d[key]
                        args = m.groups()
                        break
    for i, a in enumerate(args):
        out = out.replace("{%d}" % i, str(a))
    return out


def make_translator(lang: str):
    def _(text, *args):
        return translate(lang, text, *args)
    return _


def js_dict(lang: str) -> dict:
    """Brauzer (JS) uchun lug'at: {uz: tarjima}. O'zbek tilida bo'sh."""
    return dict(_DICTS.get(lang, {}))
