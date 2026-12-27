# EconoHorizon Metals

ربات قیمت فلزات برای کانال @EconoHorizon_Metals. اجرای GitHub Actions با درخواست زمان‌بندی‌شدهٔ cron-job.org هر ۱۵ دقیقه. زمان نمایش Asia/Tehran.

## وضعیت فعلی
انتشار فعال است. پیش‌نمایش را از Actions → Metals prices → Run workflow → preview انجام دهید. سرویس cron-job.org با ارسال درخواست workflow_dispatch و ورودی mode=send هر بار پیام تازه ارسال می‌کند؛ PUBLISH_ENABLED=true ضروری است. زمان‌بندی داخلی حذف شد.

## کلیدها (Secrets)
در Settings → Secrets and variables → Actions → New repository secret وارد کنید. هرگز در فایل یا چت قرار ندهید.
- TELEGRAM_BOT_TOKEN: توکن BotFather
- TALASANJ_KEY: کلید رایگان از @taalasanj_bot (API برنامه‌نویسان)، برای ۹۶ درخواست روزانه؛ ذکر منبع الزامی.
- GOLDPRICE_API_KEY: کلید رایگان goldprice.dev، برای درصد بسته‌شدن قبلی و سهمیه مستقل (یک درخواست در هر اجرا).
- METAL_SENTINEL_KEY: اختیاری، کلید پلن رایگان Metal Sentinel در RapidAPI برای آلومینیوم (یک درخواست در هر اجرا). فقط پلن بدون هزینه و بدون اضافه‌مصرف پولی؛ در صورت عدم امکان، تنظیم نکنید.
- COINGECKO_API_KEY: اختیاری، کلید Demo برای نرخ USDT/USD، فقط در صورت مجاز بودن کاربرد و بازنشر.

## متغیرها (Variables)
- NOBITEX_APPROVED: پس از بررسی حق نمایش عمومی داده، true شود.
- COINGECKO_APPROVED: پس از بررسی مجوز کاربرد و نمایش، true شود.
- PUBLISH_ENABLED: پیش‌فرض unset/false؛ فقط پس از تأیید مالک کانال true شود.
- TELEGRAM_MESSAGE_ID: اختیاری؛ فقط برای ویرایش دستی پیام مشخص.

## انتشار
پس از تأیید صریح مالک و تأیید صحت داده و مجوز نمایش، PUBLISH_ENABLED را true کنید و از اجرای دستی mode=send برای نخستین پیام استفاده کنید. شناسه پیام از لاگ اجرای موفق برداشته شود. TELEGRAM_MESSAGE_ID را تنظیم کنید. اجرای زمان‌بندی شده هر بار پیام جدید می‌فرستد و تاریخچه پیام‌های قبلی را حفظ می‌کند. در صورت شکست ارسال، برنامه همان درخواست را تکرار نمی‌کند. برای توقف، PUBLISH_ENABLED را false کنید. هیچ توکنی به خروجی برنامه چاپ نمی‌شود.

## منابع و محدودیت‌ها
- [طلاسنج](https://talasanj.info): ۱۸ عیار و سکه‌ها؛ ۳۰ درخواست آزمایشی بدون کلید در روز به ازای IP. کلید رایگان مورد نیاز اجرای مداوم.
- [goldprice.dev](https://goldprice.dev): اونس طلا و نقره، مس نقدی؛ قیمت آزاد ۱۵ دقیقه تأخیر، درصد تغییر با کلید. واحد مس پوند، تبدیل به تن متریک.
- [Metal Sentinel](https://metal-sentinel.com): آلومینیوم با کلید اختیاری؛ واحد پوند، تبدیل به تن متریک؛ پلن رایگان ۷۵۰۰ درخواست ماهانه، ذکر منبع. داده آزمایش نشده.
- [مستندات عمومی Nobitex](https://github.com/nobitex/docs-api): آخرین معامله تتر در بازار ریالی، تبدیل به تومان با تقسیم بر ۱۰؛ مجوز نمایش عمومی هنوز نیازمند بررسی.
- [CoinGecko](https://www.coingecko.com): تتر/دلار، تغییر ۲۴ ساعت؛ نیازمند کلید و بررسی شرایط استفاده.
- نقره فیزیکی ۹۹۹، مس، آهن و آلومینیوم بازار ایران و سنگ‌آهن جهانی: هنوز منبع رایگان و قابل بازنشر تأیید نشده؛ در دسترس نیست. برآورد تبدیل جهانی به تومان نرخ فیزیکی بازار ایران نیست.
- وضعیت بازار و زمان منبع فقط در صورت وجود داده معتبر نمایش داده می‌شود. در صورت قطع منبع، مقدار ناموجود نشان داده می‌شود. آرشیو آخرین قیمت معتبر هنوز پیاده‌سازی نشده.
- GitHub Actions اجرای استاندارد در مخزن عمومی رایگان است. زمان‌بندی خارجی ۱۵ دقیقه‌ای ممکن است تحت تأثیر تأخیر سرویس‌ها قرار گیرد. کلید محدود Actions را پیش از انقضا در سرویس زمان‌بندی جایگزین کنید.

## Test status
Offline fixture checks, manual Telegram sending/editing, and a scheduled edit have succeeded. External workflow dispatch preview succeeded. Scheduled new-post mode awaits its first external scheduled execution.
