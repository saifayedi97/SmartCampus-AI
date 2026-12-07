"""Multilingual response templates (FR / Tunisian Arabizi / Tunisian Arabic / EN).

Used as the deterministic answer when no LLM is configured, and as the factual
draft the LLM rewrites when one is available.
"""

T: dict[str, dict[str, str]] = {
    "greeting": {
        "fr": "Bonjour et bienvenue ! Je suis SmartCampus AI, votre conseiller d'orientation IIT / ISB. Parlez-moi de vous : votre niveau (bac, licence…) et ce que vous aimez étudier.",
        "tn_arabizi": "Aslema w mar7ba bik ! Ena SmartCampus AI, nejjem n3awnek t5tar el formation elli tnasbek fel IIT walla ISB. A7kili 3lik chwaya : chnowa niveau mte3ek (bac, licence…) w chnowa t7eb taqra ?",
        "tn_arabic": "عسلامة ومرحبا بيك! أنا SmartCampus AI، نجم نعاونك تختار التكوين اللي يناسبك في IIT ولا ISB. احكيلي شوية عليك: شنوة مستواك (باك، ليسانس…) وشنوة تحب تقرا؟",
        "en": "Hello and welcome! I'm SmartCampus AI, your IIT / ISB orientation advisor. Tell me about yourself: your level (bac, bachelor…) and what you like to study.",
    },
    "thanks": {
        "fr": "Avec plaisir ! Je reste disponible si vous avez d'autres questions sur les formations ou la préinscription.",
        "tn_arabizi": "Bla jmil ! Ena hna ken 3andek ay so2el e5er 3al formations walla el préinscription.",
        "tn_arabic": "بلا جميل! أنا هنا كان عندك أي سؤال آخر على التكوينات ولا التسجيل.",
        "en": "You're welcome! I'm here if you have more questions about programs or pre-registration.",
    },
    "ask_level": {
        "fr": "Pour bien vous orienter : quel est votre niveau actuel ? (élève de terminale / bac obtenu, en prépa, licence…)",
        "tn_arabizi": "Bech nwajhek mli7 : chnowa niveau mte3ek tawa ? (fel bac, 5dhit el bac, fi prepa, licence…)",
        "tn_arabic": "باش نوجهك مليح: شنوة مستواك توا؟ (في الباك، خذيت الباك، في البريبا، ليسانس…)",
        "en": "To guide you well: what is your current level? (final high-school year / bac obtained, prep class, bachelor…)",
    },
    "ask_interests": {
        "fr": "Quelles matières ou quels domaines vous plaisent le plus ? (maths, informatique, IA, électronique, mécanique, business…)",
        "tn_arabizi": "Chnowa el mawed walla el domaines elli t7ebhom akther ? (maths, info, IA, électronique, mécanique, business…)",
        "tn_arabic": "شنوة المواد ولا المجالات اللي تحبهم أكثر؟ (رياضيات، إعلامية، ذكاء اصطناعي، إلكترونيك، ميكانيك، بيزنس…)",
        "en": "Which subjects or fields do you enjoy most? (math, computer science, AI, electronics, mechanics, business…)",
    },
    "ask_bac_section": {
        "fr": "Quelle est votre section du bac ? (Maths, Sciences expérimentales, Informatique, Technique, Économie & Gestion…)",
        "tn_arabizi": "Chnia section mte3ek fel bac ? (Math, Sciences, Info, Technique, Eco…)",
        "tn_arabic": "شنية الشعبة متاعك في الباك؟ (رياضيات، علوم تجريبية، إعلامية، تقنية، اقتصاد وتصرف…)",
        "en": "What is your bac section? (Math, Experimental sciences, Computer science, Technical, Economics & Management…)",
    },
    "ask_pedagogy": {
        "fr": "Vous préférez une formation plutôt pratique (projets, terrain) ou plutôt théorique et intensive ?",
        "tn_arabizi": "T7eb formation pratique (projets, tatbi9) walla théorique w intensive akther ?",
        "tn_arabic": "تحب تكوين تطبيقي (مشاريع، تطبيق) ولا نظري ومكثف أكثر؟",
        "en": "Do you prefer a hands-on program (projects, practice) or a more theoretical, intensive one?",
    },
    "ask_career_goal": {
        "fr": "Avez-vous déjà une idée du métier ou de l'objectif professionnel visé (ingénieur, développeur, data scientist, entrepreneur…) ?",
        "tn_arabizi": "3andek fekra 3al métier elli t7eb tousallou ? (ingénieur, développeur, data scientist, entrepreneur…)",
        "tn_arabic": "عندك فكرة على الخدمة اللي تحب توصلها؟ (مهندس، مطور، data scientist، صاحب مشروع…)",
        "en": "Do you already have a career goal in mind (engineer, developer, data scientist, entrepreneur…)?",
    },
    "ask_grades": {
        "fr": "Combien avez-vous (ou pensez-vous avoir) en {subjects} ? Sur 20, par exemple « maths 15, physique 12 ». Cela m'aide à voir si la prépa ou une licence vous convient mieux.",
        "tn_arabizi": "9adeh jebt (walla tetsawer tjib) fel {subjects} ? 3la 20, matalan « math 15, physique 12 ». Hedha y3awenni nchouf el prepa walla licence a7sen lik.",
        "tn_arabic": "قداش جبت (ولا تتصور تجيب) في {subjects}؟ على 20، مثلا « رياضيات 15، فيزياء 12 ». هذا يعاوني نشوف البريبا ولا الليسانس أحسن ليك.",
        "en": "What are your grades (or expected grades) in {subjects}? Out of 20, for example \"math 15, physics 12\". It helps me see whether prep classes or a bachelor suits you better.",
    },
    "account_created": {
        "fr": "Votre compte candidat est créé (identifiant : {email}). Le bouton ci-dessous vous connecte directement à votre espace, sur ce téléphone ou un autre (lien aussi envoyé par e-mail, valable 7 jours) : vous y passerez le QCM et choisirez votre mot de passe.",
        "tn_arabizi": "Compte el candidat mte3ek t3mal (identifiant : {email}). El bouton louta yda5lek directement lel espace mte3ek, men hedha el téléphone walla men ay appareil (el lien zeda fel email, sel7 7 ayem) : ta3mel fih el QCM w t5tar el mot de passe mte3ek.",
        "tn_arabic": "الحساب متاعك تعمل (المعرّف: {email}). الزر اللوطا يدخّلك طول للفضاء متاعك، من هذا التليفون ولا من أي جهاز (الرابط زادة في الإيميل، صالح 7 أيام): تعدّي فيه الـQCM وتختار كلمة السر متاعك.",
        "en": "Your candidate account is created (login: {email}). The button below signs you straight into your space, on this phone or any other device (the link is also in your e-mail, valid 7 days): take the quiz there and choose your password.",
    },
    "list_join": {
        "fr": "{head} et {last}",
        "tn_arabizi": "{head} w {last}",
        "tn_arabic": "{head} و{last}",
        "en": "{head} and {last}",
    },
    "ask_average": {
        "fr": "Et votre moyenne générale (au bac, ou celle que vous visez) sur 20 ? Si vous ne savez pas encore, dites-le simplement.",
        "tn_arabizi": "W el moyenne générale mte3ek (fel bac walla elli tetsawarha) 3la 20 ? Ken mazelt ma ta3rafch, 9olli 3adi.",
        "tn_arabic": "والمعدل العام متاعك (في الباك ولا اللي تتصورو) على 20؟ كان مازلت ما تعرفش، قلّي عادي.",
        "en": "And your overall average (at the bac, or the one you expect) out of 20? If you don't know yet, just say so.",
    },
    "profile_ack": {
        "fr": "C'est noté : {facts}.",
        "tn_arabizi": "Behi, sajjelt : {facts}.",
        "tn_arabic": "باهي، سجلت: {facts}.",
        "en": "Got it: {facts}.",
    },
    "recommend_intro": {
        "fr": "D'après votre profil, voici les parcours qui vous correspondent le mieux (ce sont des propositions, le choix final vous appartient) :",
        "tn_arabizi": "7asb el profil mte3ek, hedhom el parcours elli ynasbouk akther (houma propositions bark, el 9rar lik) :",
        "tn_arabic": "حسب البروفيل متاعك، هاذوما المسالك اللي يناسبوك أكثر (هوما اقتراحات برك، القرار ليك):",
        "en": "Based on your profile, here are the programs that fit you best (these are suggestions, the final choice is yours):",
    },
    "recommend_outro": {
        "fr": "Souhaitez-vous comparer ces parcours, poser une question sur l'un d'eux, ou lancer votre préinscription ?",
        "tn_arabizi": "T7eb nqarnou bin el parcours hedhom, tsa2el 3la wa7ed fihom, walla tbda el préinscription ?",
        "tn_arabic": "تحب نقارنو بين المسالك هاذي، تسأل على واحد فيهم، ولا تبدا التسجيل المسبق؟",
        "en": "Would you like to compare these programs, ask about one of them, or start your pre-registration?",
    },
    "programs_intro": {
        "fr": "Voici les formations officielles actuellement proposées :",
        "tn_arabizi": "Hedhom el formations officielles elli mawjoudin tawa :",
        "tn_arabic": "هاذوما التكوينات الرسمية الموجودة توا:",
        "en": "Here are the official programs currently offered:",
    },
    "programs_outro": {
        "fr": "Dites-moi ce que vous aimez étudier et je vous proposerai les plus adaptées.",
        "tn_arabizi": "Qolli chnowa t7eb taqra w nsa3dek tkhtar elli ynasbek.",
        "tn_arabic": "قلي شنوة تحب تقرا ونعاونك تختار اللي يناسبك.",
        "en": "Tell me what you like to study and I'll suggest the best matches.",
    },
    "rag_intro": {
        "fr": "D'après les informations officielles :",
        "tn_arabizi": "7asb el ma3loumet el officielles :",
        "tn_arabic": "حسب المعلومات الرسمية:",
        "en": "According to the official information:",
    },
    "rag_none": {
        "fr": "Je n'ai pas trouvé cette information dans les documents officiels. Je transmets votre question à un conseiller qui vous répondra.",
        "tn_arabizi": "Ma lqitech el ma3louma hedhi fel documents officiels. Bech nab3eth so2lek l conseiller w yjawbek.",
        "tn_arabic": "ما لقيتش المعلومة هاذي في الوثائق الرسمية. باش نبعث سؤالك لمستشار ويجاوبك.",
        "en": "I couldn't find this in the official documents. I'm forwarding your question to an advisor who will get back to you.",
    },
    "compare_intro": {
        "fr": "Voici une comparaison des parcours :",
        "tn_arabizi": "Hedhi moqarna bin el parcours :",
        "tn_arabic": "هاذي مقارنة بين المسالك:",
        "en": "Here is a comparison of the programs:",
    },
    "prereg_need_program": {
        "fr": "Avec plaisir ! Pour quelle formation souhaitez-vous vous préinscrire ? Je peux d'abord vous orienter si vous hésitez.",
        "tn_arabizi": "Behi ! Fi ama formation t7eb tsajel ? Ken mhayer nejem nwajhek 9bal.",
        "tn_arabic": "باهي! في أما تكوين تحب تسجل؟ كان محير نجم نوجهك قبل.",
        "en": "Sure! Which program would you like to pre-register for? I can guide you first if you're unsure.",
    },
    "prereg_start": {
        "fr": "Parfait, je lance votre préinscription pour « {program} ». J'ai besoin de quelques informations.",
        "tn_arabizi": "Mriguel, bech nbda el préinscription mte3ek fi « {program} ». N7eb chwaya ma3loumet.",
        "tn_arabic": "مريقل، باش نبدا التسجيل المسبق متاعك في « {program} ». نحتاج شوية معلومات.",
        "en": "Great, I'm starting your pre-registration for “{program}”. I need a few details.",
    },
    "ask_full_name": {
        "fr": "Quel est votre nom et prénom ?",
        "tn_arabizi": "Chnowa esmek w la9bek ?",
        "tn_arabic": "شنوة اسمك ولقبك؟",
        "en": "What is your full name?",
    },
    "ask_email": {
        "fr": "Quelle est votre adresse e-mail ? (pour recevoir la confirmation et le QCM)",
        "tn_arabizi": "A3tini el email mte3ek (bech touslek el confirmation w el QCM).",
        "tn_arabic": "اعطيني الإيمايل متاعك (باش توصلك التأكيد والـQCM).",
        "en": "What is your email address? (to receive the confirmation and the quiz)",
    },
    "ask_phone": {
        "fr": "Et votre numéro de téléphone ?",
        "tn_arabizi": "W numéro el téléphone mte3ek ?",
        "tn_arabic": "ونومرو التليفون متاعك؟",
        "en": "And your phone number?",
    },
    "invalid_email": {
        "fr": "Cette adresse e-mail ne semble pas valide, pouvez-vous la vérifier ?",
        "tn_arabizi": "El email hedha ma yabdach s7i7, tnajem tthabet ?",
        "tn_arabic": "الإيمايل هذا ما يبانش صحيح، تنجم تثبت؟",
        "en": "That email doesn't look valid, could you check it?",
    },
    "ask_consent": {
        "fr": "Acceptez-vous que l'IIT/ISB conserve et traite ces données pour votre candidature et vous recontacte ? (oui / non)",
        "tn_arabizi": "Twefe9 elli el IIT/ISB y5aliw el donnees hedhom l candidature mte3ek w ykalmouk ? (ey / le)",
        "tn_arabic": "توافق اللي IIT/ISB يخليو المعطيات هاذي للترشح متاعك ويكلموك؟ (إي / لا)",
        "en": "Do you agree that IIT/ISB stores and processes this data for your application and contacts you? (yes / no)",
    },
    "prereg_done": {
        "fr": "✅ Votre préinscription n°{id} pour « {program} » est enregistrée. Un e-mail de confirmation a été envoyé à {email}. Étape suivante : un QCM personnalisé (10 min) pour préparer votre entretien.",
        "tn_arabizi": "✅ El préinscription n°{id} fi « {program} » tsajlet. Ba3thnalek email confirmation l {email}. El 5atwa ejjeya : QCM personnalisé (10 d9aye9) bech tet7adher lel entretien.",
        "tn_arabic": "✅ التسجيل المسبق عدد {id} في « {program} » تسجل. بعثنالك إيمايل تأكيد لـ {email}. الخطوة الجاية: QCM مخصص (10 دقايق) باش تتحضر للمقابلة.",
        "en": "✅ Your pre-registration #{id} for “{program}” is saved. A confirmation email was sent to {email}. Next step: a personalised 10-minute quiz to prepare your interview.",
    },
    "prereg_login_required": {
        "fr": "Un compte existe déjà avec cet e-mail. Connectez-vous à votre espace candidat pour finaliser la préinscription en toute sécurité.",
        "tn_arabizi": "Famma compte deja b el email hedha. Odkhol l espace candidat mte3ek bech tkammel el préinscription.",
        "tn_arabic": "فما كونت موجود بالإيمايل هذا. ادخل لفضاء المترشح متاعك باش تكمل التسجيل.",
        "en": "An account already exists with this email. Please log in to your candidate space to finish the pre-registration securely.",
    },
    "prereg_declined": {
        "fr": "Pas de souci, sans votre consentement je n'enregistre rien. Vous pourrez reprendre la préinscription quand vous voulez.",
        "tn_arabizi": "Mafammech mochkla, bla mouwef9tek ma nsajel chay. Tnajem tkammel wa9t ma t7eb.",
        "tn_arabic": "ما فماش مشكلة، بلا موافقتك ما نسجل شي. تنجم تكمل وقت ما تحب.",
        "en": "No problem, without your consent I won't save anything. You can resume whenever you like.",
    },
    "qcm_ready": {
        "fr": "Votre QCM personnalisé pour « {program} » est prêt ({n} questions). Vous pouvez le passer depuis votre espace candidat.",
        "tn_arabizi": "El QCM mte3ek l « {program} » wjed ({n} as2la). Tnajem t3addih men espace candidat.",
        "tn_arabic": "الـQCM متاعك لـ « {program} » واجد ({n} أسئلة). تنجم تعديه من فضاء المترشح.",
        "en": "Your personalised quiz for “{program}” is ready ({n} questions). You can take it from your candidate space.",
    },
    "qcm_need_prereg": {
        "fr": "Le QCM est généré après la préinscription, selon la formation choisie. Voulez-vous lancer votre préinscription ?",
        "tn_arabizi": "El QCM yetsna3 ba3d el préinscription 7asb el formation. T7eb tbda el préinscription ?",
        "tn_arabic": "الـQCM يتعمل بعد التسجيل المسبق حسب التكوين. تحب تبدا التسجيل؟",
        "en": "The quiz is generated after pre-registration, based on the chosen program. Shall we start your pre-registration?",
    },
    "appt_propose": {
        "fr": "Voici les prochains créneaux d'entretien disponibles. Répondez avec le numéro du créneau souhaité :",
        "tn_arabizi": "Hedhom el mawa3ed el disponibles lel entretien. Jawebni b numéro el créneau elli y5allik :",
        "tn_arabic": "هاذوما المواعيد المتوفرة للمقابلة. جاوبني بنومرو الموعد اللي يناسبك:",
        "en": "Here are the next available interview slots. Reply with the number of the slot you want:",
    },
    "appt_none": {
        "fr": "Aucun créneau n'est disponible pour le moment. J'ai prévenu le responsable des entretiens, qui vous proposera une date.",
        "tn_arabizi": "Ma famma 7atta créneau disponible tawa. 5abbart el responsable mta3 el entretiens w bech yeqtarahlek date.",
        "tn_arabic": "ما فما حتى موعد متوفر توا. خبرت المسؤول على المقابلات وباش يقترحلك تاريخ.",
        "en": "No slot is available right now. I've notified the interview manager, who will propose a date.",
    },
    "appt_confirmed": {
        "fr": "📅 Rendez-vous confirmé le {when} ({location}). Une invitation (avec fichier calendrier) a été envoyée par e-mail.",
        "tn_arabizi": "📅 El rendez-vous t2akked nhar {when} ({location}). Ba3thnalek invitation bel email.",
        "tn_arabic": "📅 الموعد تأكد نهار {when} ({location}). بعثنالك دعوة بالإيمايل.",
        "en": "📅 Appointment confirmed on {when} ({location}). An invitation (with calendar file) was emailed to you.",
    },
    "appt_need_prereg": {
        "fr": "Le rendez-vous d'entretien se planifie après la préinscription et le QCM. Voulez-vous commencer la préinscription ?",
        "tn_arabizi": "El rendez-vous yetsna3 ba3d el préinscription w el QCM. T7eb tbda el préinscription ?",
        "tn_arabic": "الموعد يتعمل بعد التسجيل والـQCM. تحب تبدا التسجيل؟",
        "en": "The interview is scheduled after pre-registration and the quiz. Shall we start the pre-registration?",
    },
    "appt_need_qcm": {
        "fr": "Avant de fixer l'entretien, merci de passer votre QCM personnalisé dans l'espace candidat (≈10 min).",
        "tn_arabizi": "9bal ma nresserviw el entretien, 3addi el QCM mte3ek fel espace candidat (≈10 d9aye9).",
        "tn_arabic": "قبل ما نحجزو المقابلة، عدي الـQCM متاعك في فضاء المترشح (≈10 دقايق).",
        "en": "Before booking the interview, please take your personalised quiz in the candidate space (≈10 min).",
    },
    "appt_invalid": {
        "fr": "Je n'ai pas reconnu ce créneau. Répondez avec un numéro de la liste (ex. 1).",
        "tn_arabizi": "Ma fhemtech ama créneau. Jawebni b numéro men el liste (mathalan 1).",
        "tn_arabic": "ما فهمتش أما موعد. جاوبني بنومرو من الليستة (مثلا 1).",
        "en": "I didn't recognise that slot. Reply with a number from the list (e.g. 1).",
    },
    "human_escalated": {
        "fr": "Je transmets votre demande à un conseiller humain (ticket n°{id}). Il vous recontactera rapidement. En attendant, je reste à votre disposition.",
        "tn_arabizi": "Bech nab3eth talbek l conseiller (ticket n°{id}). Bech ykalmek fissa3. W ena dima hna.",
        "tn_arabic": "باش نبعث طلبك لمستشار (تذكرة عدد {id}). باش يكلمك فيسع. وأنا ديما هنا.",
        "en": "I'm forwarding your request to a human advisor (ticket #{id}). They'll contact you soon. Meanwhile, I'm still here.",
    },
    "fallback": {
        "fr": "Je peux vous aider à découvrir les formations IIT / ISB, trouver votre orientation, connaître les frais et conditions, ou lancer votre préinscription. Que souhaitez-vous faire ?",
        "tn_arabizi": "Nejjem n3awnek ta3ref el formations IIT / ISB, tl9a orientation mte3ek, ta3ref el frais w chrout, walla tbda préinscription. Chnowa t7eb ?",
        "tn_arabic": "نجم نعاونك تعرف التكوينات IIT / ISB، تلقى التوجيه متاعك، تعرف المعاليم والشروط، ولا تبدا التسجيل. شنوة تحب؟",
        "en": "I can help you explore IIT / ISB programs, find your orientation, check fees and requirements, or start your pre-registration. What would you like to do?",
    },
}

SUGGESTIONS: dict[str, dict[str, list[str]]] = {
    "start": {
        "fr": ["Les parcours IIT / ISB", "Trouver mon orientation", "Frais de scolarité"],
        "tn_arabizi": ["Chnowa el formations ?", "3aweni nkhtar", "9adech el flous ?"],
        "tn_arabic": ["شنية التكوينات؟", "عاوني نختار", "قداش المعاليم؟"],
        "en": ["IIT / ISB programs", "Help me choose", "Tuition fees"],
    },
    "after_reco": {
        "fr": ["Comparer ces parcours", "Me préinscrire", "Parler à un conseiller"],
        "tn_arabizi": ["Qaren bin el parcours", "Nheb nsajel", "Nheb nkalem conseiller"],
        "tn_arabic": ["قارن بين المسالك", "نحب نسجل", "نحب نكلم مستشار"],
        "en": ["Compare these programs", "Pre-register", "Talk to an advisor"],
    },
    "consent": {
        "fr": ["Oui", "Non"], "tn_arabizi": ["Ey", "Le"], "tn_arabic": ["إي", "لا"], "en": ["Yes", "No"],
    },
}

SUBJECT_LABELS = {
    "fr": {"math": "maths", "physique": "physique", "info": "informatique", "sciences": "SVT", "eco": "économie-gestion",
           "technique": "technique", "francais": "français", "anglais": "anglais"},
    "tn_arabizi": {"math": "math", "physique": "physique", "info": "info", "sciences": "SVT", "eco": "eco w gestion",
                   "technique": "technique", "francais": "français", "anglais": "anglais"},
    "tn_arabic": {"math": "الرياضيات", "physique": "الفيزياء", "info": "الإعلامية", "sciences": "علوم الحياة", "eco": "الاقتصاد والتصرف",
                  "technique": "التقنية", "francais": "الفرنسية", "anglais": "الأنقليزية"},
    "en": {"math": "math", "physique": "physics", "info": "computer science", "sciences": "biology", "eco": "economics",
           "technique": "technology", "francais": "French", "anglais": "English"},
}

FACT_LABELS = {
    "level": {"BAC": "en terminale (bac)", "BAC_OBTAINED": "bac obtenu", "PREPA": "en prépa", "LICENCE": "licence", "MASTER": "master"},
}


def lang_key(language: str) -> str:
    return "tn_arabic" if language == "ar" else language if language in ("fr", "tn_arabizi", "tn_arabic", "en") else "fr"


def t(key: str, language: str, **kwargs) -> str:
    entry = T[key]
    text = entry.get(lang_key(language)) or entry["fr"]
    return text.format(**kwargs) if kwargs else text


def suggestions(key: str, language: str) -> list[str]:
    entry = SUGGESTIONS[key]
    return entry.get(lang_key(language)) or entry["fr"]
