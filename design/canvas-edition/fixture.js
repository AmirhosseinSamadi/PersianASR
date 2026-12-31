'use strict';
function gardenFixture(){
const meetingTitle = 'بازطراحی باغ‌راه نارون';
const people = [
  {name:'رها نادری',initial:'رن',role:'طراح منظر',tone:'sage'},
  {name:'کیان مهر',initial:'کم',role:'معمار پروژه',tone:'clay'},
  {name:'سارا نوری',initial:'سن',role:'هماهنگ‌کننده',tone:'iris'}
];
const excerpts = [
  {who:0, text:'مسیر شرقی را برای مرحلهٔ اول انتخاب کردیم.'},
  {who:1, text:'من نقشهٔ مسیر را تا دوشنبه می‌فرستم.'},
  {who:2, text:'روشنایی ورودی را بعد از بازدید بررسی کنیم.'},
  {who:2, text:'هزینهٔ آبیاری هنوز مشخص نیست.'},
  {who:0, text:'حفظ درخت‌های قدیمی شرط اجرای طرح است.'}
];
const initialFindings = [
  {id:'route',kind:'decision',text:'مسیر شرقی برای مرحلهٔ اول انتخاب شد.',refs:[0,4],status:'accepted',origin:'ai',condition:'حفظ درخت‌های قدیمی'},
  {id:'map',kind:'action',text:'ارسال نقشهٔ مسیر شرقی',refs:[1],status:'pending',origin:'ai',owner:'کیان مهر',due:'سه‌شنبه'},
  {id:'light',kind:'decision',text:'نورپردازی ورودی تصویب شد.',refs:[2],status:'pending',origin:'ai'},
  {id:'water',kind:'question',text:'هزینهٔ آبیاری باغ‌راه چقدر خواهد بود؟',refs:[3],status:'accepted',origin:'human'}
];
return {id:'garden',title:meetingTitle,people,excerpts,findings:initialFindings,timing:gardenTiming,
 folder:'دفتر طراحی',label:'صورت‌جلسهٔ طراحی',minutes:32,date:'۱۶ آذر ۱۴۰۵',quote:4,
 topics:[['مسیر پیاده‌روی','اولویت با مسیر شرقی و حفظ درخت‌های موجود است.'],['ورودی باغ‌راه','بررسی روشنایی به بازدید میدانی وابسته است.']],
 summary:'در نخستین مرحلهٔ بازطراحی، گروه مسیر شرقی باغ‌راه را انتخاب کرد. حفظ درخت‌های قدیمی شرط اجرای طرح است. گروه دربارهٔ نقشهٔ مسیر و روشنایی ورودی گفت‌وگو کرد. هزینهٔ آبیاری همچنان باز است.'};
}
const meeting=new URLSearchParams(location.search).get('meeting')==='technical'?technicalFixture():gardenFixture();
const {title:meetingTitle,people,excerpts,timing,findings:initialFindings}=meeting;
const typeName={decision:'تصمیم',action:'اقدام',question:'پرسش باز'};
const statusName={accepted:'تأییدشده',pending:'در انتظار بازبینی',rejected:'ردشده'};
const originName={ai:'پیشنهاد دستیار',human:'ثبت انسانی',edited:'ویرایش انسانی'};
const presets={'saffron-dream':'رؤیای زعفران','iris-garden':'باغ زنبق',sorbet:'سوربه',moonlight:'مهتاب',nocturne:'شبانه'};
const covers={
 crocus:{name:'گل زعفران',alt:'گل‌های زعفران با گلبرگ‌های بنفش و رشته‌های سرخ روی کاغذ طلایی'},
 geometry:{name:'هشت‌پر',alt:'نقش‌های هندسی هشت‌پر و قوس‌های ترسیمی با مرکب زنبقی'},
 water:{name:'آبراه',alt:'مسیر شاخه‌شاخهٔ آب میان خطوط تراز یک چاپ دستی'}
};
const accents={iris:'زنبقی',berry:'توتی',ochre:'اُخرایی'};
const sections={summary:'خلاصهٔ جلسه',topics:'محورهای گفت‌وگو',decisions:'تصمیم‌ها',actions:'اقدام‌ها',questions:'پرسش‌های باز'};
const modeName={appearance:'ظاهر سند',evidence:'شاهد جلسه',people:'شرکت‌کنندگان',finding:'بررسی یافته',audio:'صدا و رونوشت'};
const defaultPrefs={theme:'saffron-dream',accent:'iris',art:null,coverSize:null,dark:false,cover:true,title:true,meta:true,width:'standard',type:'normal',image:''};

