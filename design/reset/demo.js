'use strict';

const speakers = [
  {name:'مریم نادری', role:'مدیر پروژه', initials:'من', tone:'jade'},
  {name:'کاوه رسولی', role:'هماهنگ‌کنندهٔ عملیات', initials:'کر', tone:'amber'},
  {name:'نیلوفر فرهمند', role:'مسئول برنامه‌های محله', initials:'نف', tone:'lilac'},
];

const segments = [
  {id:'intro', start:0, end:7, speaker:0, topic:'دامنهٔ افتتاح', text:'امروز می‌خواهیم دربارهٔ دامنهٔ افتتاح آزمایشی، آماده‌سازی راهنما و ساعت کار تصمیم بگیریم.'},
  {id:'pilot', start:7, end:15, speaker:0, topic:'دامنهٔ افتتاح', text:'برای افتتاح آزمایشی فقط سالن مطالعه را باز می‌کنیم، به شرطی که تأیید کتبی ایمنی تا چهارشنبه برسد.'},
  {id:'guide', start:15, end:23, speaker:2, topic:'آمادگی برای افتتاح', text:'من متن راهنمای بازدید را تا دوشنبه آماده می‌کنم و برای چاپ می‌فرستم.'},
  {id:'hours', start:23, end:31, speaker:1, topic:'ساعت کار', text:'پنجشنبه تا ساعت هشت بودن فقط یک پیشنهاد است. فعلاً دربارهٔ ساعت کار تصمیم نگرفته‌ایم.'},
  {id:'signage', start:31, end:40, speaker:1, topic:'آمادگی برای افتتاح', text:'من جانمایی تابلوهای راهنما را بررسی می‌کنم. برای تحویلش هنوز موعدی ندارم.'},
  {id:'access', start:40, end:48, speaker:2, topic:'دسترسی', text:'برای ورود با ویلچر، مسیر جنوبی هم مناسب است؟ هنوز نظر مسئول ایمنی را نداریم.'},
  {id:'follow', start:48, end:55, speaker:0, topic:'ساعت کار', text:'ساعت پنجشنبه را بعد از دریافت نتیجهٔ نظرسنجی دوباره بررسی می‌کنیم. این مورد باز بماند.'},
];

const meetings = [{
  id:'library', title:'افتتاح آزمایشی کتابخانهٔ محله', date:'۱۸ آذر ۱۴۰۵', team:'پروژهٔ خانهٔ محله',
  duration:55, image:'../assets/library.png',
  recap:'افتتاح آزمایشی به سالن مطالعه محدود شد و اجرای آن به تأیید ایمنی وابسته است. مسئولیت راهنمای بازدید و بررسی تابلوها روشن شد. ساعت کار هنوز باز است.',
  segments, people:speakers,
  findings:[
    {id:'decision', kind:'تصمیم مشروط', text:'فقط سالن مطالعه در مرحلهٔ آزمایشی باز شود.', condition:'تأیید کتبی ایمنی تا چهارشنبه', refs:['pilot'], status:'accepted', origin:'ai'},
    {id:'task', kind:'اقدام', text:'متن راهنمای بازدید برای چاپ آماده شود.', owner:'نیلوفر فرهمند', deadline:'تا سه‌شنبه', refs:['guide'], status:'pending', origin:'ai'},
    {id:'bad', kind:'تصمیم پیشنهادی', text:'کتابخانه پنجشنبه‌ها تا ساعت هشت باز می‌ماند.', refs:['hours'], status:'pending', origin:'ai'},
    {id:'task2', kind:'اقدام', text:'جانمایی تابلوهای راهنما بررسی شود.', owner:'کاوه رسولی', deadline:'', refs:['signage'], status:'accepted', origin:'ai'},
    {id:'question', kind:'پرسش باز', text:'آیا مسیر جنوبی برای ورود با ویلچر مناسب است؟', refs:['access'], status:'accepted', origin:'human'},
  ],
},{
  id:'budget', title:'مرور هزینه‌های تجهیزات', date:'۱۵ آذر ۱۴۰۵', team:'امور اجرایی', duration:55,
  recap:'برآورد تجهیز سالن مرور شد. پیش‌فاکتور تازه مبنای بررسی بعدی است و خرید هنوز تصویب نشده است.',
  people:speakers, segments:[
    {id:'quote', start:8, end:20, speaker:1, topic:'پیش‌فاکتور', text:'من پیش‌فاکتور نورپردازی را تا شنبه می‌گیرم. امروز خرید را تأیید نمی‌کنیم.'},
    {id:'question', start:25, end:42, speaker:0, topic:'هزینه', text:'آیا هزینهٔ نصب هم در رقم پیش‌فاکتور آمده است؟ پاسخ فعلاً مشخص نیست.'},
  ],
  findings:[
    {id:'task', kind:'اقدام', text:'پیش‌فاکتور تازهٔ نورپردازی دریافت شود.', owner:'کاوه رسولی', deadline:'تا شنبه', refs:['quote'], status:'accepted', origin:'human'},
    {id:'question', kind:'پرسش باز', text:'آیا پیش‌فاکتور هزینهٔ نصب را هم پوشش می‌دهد؟', refs:['question'], status:'accepted', origin:'ai'},
  ],
},{
  id:'events', title:'هماهنگی برنامه‌های زمستان', date:'۹ آذر ۱۴۰۵', team:'برنامه‌های محله', duration:55,
  recap:'برای نخستین نشست کتاب‌خوانی، سالن کوچک انتخاب شد. ظرفیت ثبت‌نام پس از بازدید اعلام خواهد شد.',
  people:speakers, segments:[
    {id:'room', start:6, end:20, speaker:2, topic:'برنامه‌ریزی', text:'برای نخستین نشست کتاب‌خوانی سالن کوچک را انتخاب کردیم.'},
    {id:'capacity', start:26, end:38, speaker:1, topic:'ظرفیت', text:'ظرفیت دقیق ثبت‌نام هنوز روشن نیست. بعد از بازدید به آن برمی‌گردیم.'},
  ],
  findings:[
    {id:'decision', kind:'تصمیم', text:'نخستین نشست کتاب‌خوانی در سالن کوچک برگزار شود.', refs:['room'], status:'accepted', origin:'ai'},
    {id:'question', kind:'پرسش باز', text:'ظرفیت دقیق ثبت‌نام چند نفر است؟', refs:['capacity'], status:'accepted', origin:'human'},
  ],
}];
