"""English for every Russian string wrapped in _(…), keyed by the Russian.

Edit the English here directly. RU_ONLY: strings meant only for the
author (/admin and notices to the admin chat) — Russian in both bots.
"""

EN: dict[str, str] = {
    '✍️ Напишите одним сообщением, что сказал ребёнок или какой вопрос задал.\n\nЛучше дословно — дословные ответы и есть самое интересное. Если это было во время урока, бот пришлёт открытку с мыслью ребёнка.\n\nЭти ответы собираются в коллекцию — из них вырастают новые уроки. Свои записи можно посмотреть командой /notes, удалить — командой /mydata.':
        "✍️ Write in one message what your child said or what question they asked.\n\nWord for word is best — the exact words are the most interesting part. If it was during a lesson, the bot will send you a postcard with your child's thought.\n\nThese answers go into a collection, and new lessons grow out of them. You can see your notes with /notes and delete them with /mydata.",
    'Запись на занятия пока закрыта. Уроки в боте работают как обычно — /start.':
        'Sign-up for classes is closed for now. The lessons in the bot work as usual — /start.',
    '🎓 <b>Занятия с автором бота</b>\n\nЭто живые занятия онлайн: небольшая группа, раз в неделю, ведёт автор бота.\n\nНапишите одним сообщением <b>город или часовой пояс</b> и <b>возраст ребёнка</b>. Например: «Бали, 9 лет».\n\nЭто ещё не запись и не оплата. Пока собираются заявки, чтобы понять, в каких часовых поясах живут семьи и какое время подойдёт всем. Когда группа соберётся, вам напишут лично. Удалить заявку можно командой /mydata.':
        "🎓 <b>Classes with the author of the bot</b>\n\nThese are live online classes: a small group, once a week, led by the author of the bot.\n\nWrite in one message your <b>city or time zone</b> and <b>your child's age</b>. For example: “Bali, 9”.\n\nThis is not a booking and not a payment yet. We are collecting requests to see which time zones families live in and what time suits everyone. When a group comes together, you will get a personal message. You can delete your request with /mydata.",
    '\n\n🎁 <b>Подарок.</b> После урока запишите, что сказал ребёнок, — и бот пришлёт открытку с его мыслью. Первым {seats} семьям, которые соберут {need} открыток, я дарю бесплатное место в мини-группе — живое философское занятие со мной онлайн.':
        '\n\n🎁 <b>A gift.</b> After a lesson, write down what your child said, and the bot will send you a postcard with their thought. The first {seats} families to collect {need} postcards get a free place in a mini-group — a live philosophy class with me online.',
    'Как зовут ребёнка и сколько ему лет? Это будет на открытке.\n\nНапример: «Миша, 7».':
        "What is your child's name and how old are they? It will go on the postcard.\n\nFor example: “Mia, 7”.",
    '🎁 <b>Мини-группа</b>\n\nНапишите одним сообщением <b>город или часовой пояс</b> и <b>возраст ребёнка</b>. Например: «Бали, 9 лет».\n\nЯ соберу группу во время, которое подойдёт всем, и напишу вам лично.':
        "🎁 <b>Mini-group</b>\n\nWrite in one message your <b>city or time zone</b> and <b>your child's age</b>. For example: “Bali, 9”.\n\nI will put the group together at a time that suits everyone and write to you personally.",
    'Как прошёл разговор? Одно нажатие — так уроки становятся лучше.':
        'How did the conversation go? One tap — it helps make the lessons better.',
    '🦉 <b>Философия для детей</b>\n\nКороткие разговоры с ребёнком о дружбе, правде, страхе и красоте — 10–20 минут.\n\nВы читаете вслух историю и задаёте вопрос. Отмечаете, что ответил ребёнок, — бот подсказывает, что спросить дальше. Правильных ответов здесь нет: важно, чтобы ребёнок думал сам.':
        '🦉 <b>Philosophy for Kids</b>\n\nShort conversations with your child about friendship, truth, fear and beauty — 10–20 minutes.\n\nYou read a story aloud and ask a question. You tap what your child answered, and the bot suggests what to ask next. There are no right answers here: what matters is that your child thinks for themselves.',
    '📖 <b>Откуда этот метод</b>\n\nФилософию с детьми как отдельное направление придумал американский философ <b>Мэтью Липман</b> (1923–2010). Он заметил, что даже студенты университета плохо умеют рассуждать, и решил, что учиться этому нужно гораздо раньше — в детстве. Он написал для детей философскую повесть «Открытие Гарри Стоттлмейера», а в 1974 году вместе с <b>Энн Маргарет Шарп</b> основал Институт развития философии для детей. Их подход так и называется — «Философия для детей». Главное в нём — сообщество исследования: дети вместе с ведущим обсуждают вопросы, которые сами нашли в тексте.\n\n<b>Гарет Мэтьюз</b>, американский философ, показал, что дети сами задают настоящие философские вопросы — без подсказки взрослых. В книгах «Философия и маленький ребёнок» и «Диалоги с детьми» он записал свои разговоры с детьми о времени, знании, добре и зле.\n\n<b>Оскар Бренифье</b>, французский философ-практик, ведёт философские занятия с детьми и взрослыми во многих странах. Его метод строгий: ведущий просит уточнить мысль, обосновать её и найти к ней возражение — и не даёт отделаться общими словами. Для детей он написал серию книг с вопросами вроде «Что такое жизнь?» и «Что такое свобода?».\n\n<b>Питер Уорли</b> основал в Лондоне фонд The Philosophy Foundation, который проводит философские занятия в школах. Его книга «Машина „если“» (The If Machine) — готовые планы занятий для детей от 5 до 13 лет.\n\n<b>Томас Вартенберг</b>, профессор философии из американского колледжа Маунт-Холиок, предложил говорить с детьми о философии по книжкам с картинками. Об этом его книга «Большие идеи для маленьких детей».\n\n<b>Джана Мор Лоун</b> (Jana Mohr Lone) основала Центр философии для детей при Вашингтонском университете в Сиэтле и написала книгу «Философский ребёнок».\n\nУроки этого бота опираются на то, что у них общее: правильных ответов нет; ведущий не оценивает, а спрашивает; ребёнок сам ищет причины, примеры и возражения; а лучший разговор начинается с вопроса, который зацепил ребёнка.':
        "📖 <b>Where this method comes from</b>\n\nPhilosophy for children as a field of its own was started by the American philosopher <b>Matthew Lipman</b> (1923–2010). He noticed that even university students reasoned poorly and decided this had to be learned much earlier — in childhood. He wrote a philosophical novel for children, <i>Harry Stottlemeier's Discovery</i>, and in 1974, together with <b>Ann Margaret Sharp</b>, founded the Institute for the Advancement of Philosophy for Children. Their approach is called just that — Philosophy for Children. At its heart is the community of inquiry: children and a facilitator discuss questions the children themselves found in a text.\n\n<b>Gareth Matthews</b>, an American philosopher, showed that children ask real philosophical questions on their own, without prompting from adults. In <i>Philosophy and the Young Child</i> and <i>Dialogues with Children</i> he recorded his conversations with children about time, knowledge, good and evil.\n\n<b>Oscar Brenifier</b>, a French philosophical practitioner, leads philosophy sessions with children and adults in many countries. His method is strict: the facilitator asks you to clarify a thought, give reasons for it and find an objection to it — and doesn't let you get away with vague words. For children he wrote a series of books with questions like “What is life?” and “What is freedom?”.\n\n<b>Peter Worley</b> founded The Philosophy Foundation in London, which runs philosophy sessions in schools. His book <i>The If Machine</i> is a set of ready-made session plans for children aged 5 to 13.\n\n<b>Thomas Wartenberg</b>, a philosophy professor at Mount Holyoke College in the US, suggested talking with children about philosophy through picture books. That is the subject of his book <i>Big Ideas for Little Kids</i>.\n\n<b>Jana Mohr Lone</b> founded the Center for Philosophy for Children at the University of Washington in Seattle and wrote <i>The Philosophical Child</i>.\n\nThe lessons in this bot rest on what they all share: there are no right answers; the facilitator doesn't judge but asks; the child looks for reasons, examples and objections; and the best conversation starts with a question that caught the child's interest.",
    '🧭 <b>Что спросить, если разговор ушёл в сторону</b>\n\nЭти вопросы работают в любой момент и с любым ответом ребёнка — в том числе с тем, которого нет в списке кнопок.\n\n<b>Чтобы понять, что он имел в виду:</b>\n«Что ты имеешь в виду?»\n«Можешь сказать это как-нибудь по-другому?»\n\n<b>Чтобы он сам поискал основание:</b>\n«А почему ты так думаешь?»\n«Что навело тебя на эту мысль?»\n\n<b>Чтобы проверить мысль на прочность:</b>\n«А это всегда так? Придумай случай, когда не так»\n«А если наоборот — что тогда?»\n\n<b>Чтобы стало конкретнее:</b>\n«Можешь привести пример?»\n«А с тобой такое было?»\n\n<b>Чтобы связать с уже сказанным:</b>\n«А как это связано с тем, что ты говорил раньше?»\n\n<b>И три вещи, которых лучше не делать:</b>\n— не подсказывать правильный ответ, даже когда очень хочется;\n— не соглашаться со всем подряд: «интересно, а почему?» работает лучше, чем «молодец»;\n— не бояться пауз. Ребёнку нужно время подумать, и тишина — это тоже работа.':
        "🧭 <b>What to ask if the conversation drifts</b>\n\nThese questions work at any moment and with any answer — including one that isn't among the buttons.\n\n<b>To understand what they meant:</b>\n“What do you mean?”\n“Can you say it another way?”\n\n<b>So they look for a reason themselves:</b>\n“Why do you think so?”\n“What made you think that?”\n\n<b>To test the thought:</b>\n“Is it always like that? Think of a time when it isn't.”\n“And if it were the other way round — what then?”\n\n<b>To make it concrete:</b>\n“Can you give an example?”\n“Has that ever happened to you?”\n\n<b>To connect it to what was said before:</b>\n“How does that fit with what you said earlier?”\n\n<b>And three things better not to do:</b>\n— don't hint at the right answer, even when you really want to;\n— don't agree with everything: “interesting — why?” works better than “well done”;\n— don't be afraid of pauses. Your child needs time to think, and silence is work too.",
    '🤷 <b>Если ребёнок говорит «не знаю», молчит или шутит</b>\n\nЭто нормально, особенно в первых разговорах.\n\n<b>«Не знаю»</b>\n— Подождите пять–десять секунд. Часто «не знаю» значит «я ещё думаю».\n— Сделайте вопрос меньше: «А если бы пришлось выбрать — да или нет?»\n— Дайте два варианта: «Одни думают так, а другие — так. Тебе что ближе?»\n— Скажите свою догадку и спросите: «А ты как думаешь, так может быть?»\n\n<b>Молчит</b>\n— Не повторяйте вопрос сразу: тишина — это тоже работа.\n— Спросите про героя истории, а не про самого ребёнка: про героя говорить легче.\n\n<b>Шутит</b>\n— Примите шутку всерьёз: «А если правда так — что тогда?» В шутке часто есть мысль.\n\n<b>Ребёнок устал или отвлекается</b>\n— Остановитесь. Хороший разговор на пять минут лучше, чем трудный на пятнадцать. К вопросу можно вернуться завтра за ужином.\n\n<b>Ответа нет среди кнопок</b>\n— Выберите самый похожий или «Другой ответ»: дальше подойдёт любой.':
        "🤷 <b>If your child says “I don't know”, goes quiet or jokes</b>\n\nThis is normal, especially in the first conversations.\n\n<b>“I don't know”</b>\n— Wait five to ten seconds. Often “I don't know” means “I'm still thinking”.\n— Make the question smaller: “If you had to choose — yes or no?”\n— Offer two options: “Some people think this, others think that. Which feels closer to you?”\n— Say your own guess and ask: “What do you think — could it be like that?”\n\n<b>Goes quiet</b>\n— Don't repeat the question straight away: silence is work too.\n— Ask about the character in the story rather than about your child: it's easier to talk about a character.\n\n<b>Jokes</b>\n— Take the joke seriously: “And if it really were so — what then?” There is often a thought inside a joke.\n\n<b>Your child is tired or distracted</b>\n— Stop. A good five-minute conversation is better than a hard fifteen-minute one. You can come back to the question tomorrow at dinner.\n\n<b>The answer isn't among the buttons</b>\n— Pick the closest one or “Another answer”: anything that follows will work.",
    'Почему ты так думаешь?':
        'Why do you think so?',
    '🦉 Начать разговор':
        '🦉 Start a conversation',
    '🧭 Что спросить':
        '🧭 What to ask',
    '🤷 Если «не знаю»':
        "🤷 If “I don't know”",
    '❓ Как это работает':
        '❓ How it works',
    '🦉 <b>Философия для детей</b>\n\nЭтот бот поможет вам провести философский разговор с ребёнком.':
        '🦉 <b>Philosophy for Kids</b>\n\nThis bot will help you have a philosophical conversation with your child.',
    'Здравствуйте! 👋':
        'Hello! 👋',
    '🦉 <b>Философия для детей</b>\n\nКороткие философские разговоры с ребёнком: вы читаете ему историю и задаёте вопрос, а бот подсказывает, как вести разговор дальше.\n\nЗаниматься можно двумя способами:\n🎨 <b>в приложении</b> — красиво и наглядно, там же альбом с мыслями ребёнка;\n💬 <b>прямо здесь, в чате</b> — если вам так удобнее.':
        "🦉 <b>Philosophy for Kids</b>\n\nShort philosophical conversations with your child: you read them a story and ask a question, and the bot suggests how to carry the conversation on.\n\nThere are two ways to do it:\n🎨 <b>in the app</b> — clear and good-looking, with an album of your child's thoughts;\n💬 <b>right here in the chat</b> — if that suits you better.",
    'Выберите возрастную группу:':
        'Choose an age group:',
    'Дальше ➡️':
        'Next ➡️',
    'Прочитали ➡️':
        "We've read it ➡️",
    'А у тебя какой вопрос появился после нашего разговора?':
        'What question do you have after our conversation?',
    '🔐 <b>Что хранит бот</b>\n\n— ваше имя и ник в Telegram и номер чата — чтобы бот мог вам написать;\n— когда вы запускали бота, какие уроки открывали, докуда дошли и как оценили разговор;\n— то, что вы сами записали: ответы и вопросы ребёнка.\n\nЗаписи видит автор бота. Имя и возраст ребёнка бот спрашивает только для открыток.\n\nВсё это можно удалить. Вместе с записями исчезнут открытки, отметки о пройденных уроках и напоминание. В старых резервных копиях на сервере данные могут ещё остаться.':
        "🔐 <b>What the bot stores</b>\n\n— your Telegram name, username and chat number — so the bot can write to you;\n— when you started the bot, which lessons you opened, how far you got and how you rated the conversation;\n— what you wrote down yourself: your child's answers and questions.\n\nThe author of the bot can see the notes. The bot asks for your child's name and age only for the postcards.\n\nAll of this can be deleted. Together with the notes, the postcards, the record of finished lessons and the reminder will go. Old backups on the server may still hold the data for a while.",
    '📖 Альбом мыслей':
        '📖 Album of thoughts',
    'Первые вопросы':
        'First questions',
    'Глубже':
        'Going deeper',
    '🔥 Разговорились':
        '🔥 We really talked',
    '🙂 Отвечал коротко':
        '🙂 Short answers',
    '😕 Не получилось':
        "😕 It didn't work",
    'Так бывает, и это не провал: не каждый вечер подходит для разговора.\n\n':
        "That happens, and it isn't a failure: not every evening suits a conversation.\n\n",
    '🦉 <b>Напоминание</b>\n\nСегодня можно поговорить с ребёнком — хватит пяти минут.\n\n':
        '🦉 <b>A reminder</b>\n\nToday could be a good day to talk with your child — five minutes is enough.\n\n',
    '📖 Как это устроено':
        '📖 How it works in detail',
    '🦉 <b>Философия для детей</b>\n\nЭтот бот помогает вести с ребёнком философские разговоры: о дружбе, правде, страхе, красоте, о том, что честно, а что нет.\n\nБот не разговаривает с ребёнком — разговариваете вы. Вы читаете вслух короткую историю, задаёте вопрос, отмечаете кнопкой, что ответил ребёнок, — и бот подсказывает, куда повести разговор дальше. Один разговор занимает 10–20 минут.\n\n🤝 <b>Здесь умышленно нет искусственного интеллекта.</b> Мне как автору курса важно, чтобы это был живой разговор родителя и ребёнка. Основа философской практики — умение думать самому, по-человечески, и учиться этому должны оба. Поэтому здесь нет готовых ответов: только схема и подсказки, как можно повести разговор. А все истории, вопросы, примеры и подсказки заранее подготовлены и проверены мной — автором курса и преподавателем философии.\n\n👂 <b>Слушайте ребёнка и не подводите его к «правильному» ответу</b> — такого ответа здесь нет. Цель не в том, чтобы ребёнок узнал, «как правильно», а в том, чтобы он научился думать сам: замечать свою мысль, объяснять её и проверять. И учится здесь не только ребёнок: вести такой разговор — тоже умение, и вы будете осваивать его от урока к уроку.':
        "🦉 <b>Philosophy for Kids</b>\n\nThis bot helps you have philosophical conversations with your child: about friendship, truth, fear, beauty, about what is fair and what isn't.\n\nThe bot doesn't talk to your child — you do. You read a short story aloud, ask a question, tap what your child answered, and the bot suggests where to take the conversation next. One conversation takes 10–20 minutes.\n\n🤝 <b>There is deliberately no artificial intelligence here.</b> As the author of the course, I want this to be a live conversation between a parent and a child. Philosophical practice rests on thinking for yourself, as a human being, and both of you are learning to do it. So there are no ready answers here: only a frame and hints on how the conversation might go. All the stories, questions, examples and hints were prepared and checked in advance by me — the author of the course and a philosophy teacher.\n\n👂 <b>Listen to your child and don't lead them to the “right” answer</b> — there isn't one here. The goal isn't for your child to learn “the correct answer” but to learn to think for themselves: to notice their own thought, explain it and test it. And it isn't only your child who is learning: leading a conversation like this is a skill too, and you will build it from lesson to lesson.",
    '📚 <b>Уроки идут от простого к сложному</b>\n\nПосле каждого ответа ребёнка вы делаете два шага — так работают с детьми философы-практики:\n— просите раскрыть ответ: «Почему ты так думаешь?», а если ответ непонятен — «Что ты имеешь в виду?» Короткое «да» или «нет» — ещё не мысль;\n— повторяете объяснение ребёнка своими словами и уточняете: «Я правильно понимаю?» Ребёнок слышит, что его поняли, а не оценили, и сам замечает, что именно сказал.\n\nА дальше уроки идут ступенями, и каждая добавляет одно умение:\n\n1️⃣ <b>Пересказать ответ</b> (первые три урока) — те самые два шага.\n\n2️⃣ <b>Спросить «почему?» ещё раз</b> — к причине, которую назвал ребёнок. Так ответ становится рассуждением.\n\n3️⃣ <b>Попросить пример</b>: «А можешь привести пример?», «А бывает, что не так?» Пример показывает, что ребёнок имел в виду, а случай «не так» проверяет мысль на прочность.\n\n4️⃣ <b>Найти возражение</b> (последние три урока): «А кто мог бы с тобой не согласиться? Что бы он сказал?» Мысль становится крепче, когда её проверили чужим возражением, а не только согласием.\n\nГотовых реплик бот не даёт: на каждом шаге он объясняет, что сделать и зачем, а слова находите вы. Если ребёнок молчит, под спойлером есть пример рассуждения.\n\nКак устроен этот метод и кто его авторы — по кнопке «📖 Откуда этот метод».':
        "📚 <b>The lessons go from simple to harder</b>\n\nAfter each of your child's answers you take two steps — this is how philosophical practitioners work with children:\n— ask them to open up the answer: “Why do you think so?”, and if the answer is unclear, “What do you mean?” A short “yes” or “no” isn't a thought yet;\n— repeat your child's explanation in your own words and check: “Do I understand you right?” Your child hears that they were understood rather than judged, and notices what exactly they said.\n\nAfter that the lessons climb in steps, and each step adds one skill:\n\n1️⃣ <b>Restate the answer</b> (the first three lessons) — those same two steps.\n\n2️⃣ <b>Ask “why?” once more</b> — about the reason your child gave. That is how an answer becomes reasoning.\n\n3️⃣ <b>Ask for an example</b>: “Can you give an example?”, “Is it ever not like that?” An example shows what your child meant, and a case where it's “not like that” tests the thought.\n\n4️⃣ <b>Find an objection</b> (the last three lessons): “Who might disagree with you? What would they say?” A thought grows stronger when it has been tested by someone else's objection, not only by agreement.\n\nThe bot doesn't give you lines to recite: at each step it explains what to do and why, and you find the words. If your child goes quiet, there is an example of reasoning hidden under a spoiler.\n\nHow this method works and who created it — see “📖 Where this method comes from”.",
    '🎯 <b>Если пройти все уроки</b>\n\n<b>Ребёнок научится</b> объяснять, почему он так думает, подбирать примеры и замечать, где мысль не работает, слушать другое мнение и отвечать на возражения — и задавать свои вопросы.\n\n<b>Вы научитесь</b> вести разговор без готового сценария, задавать вопросы вместо ответов и не оценивать ответ ребёнка, а помогать ему думать дальше.\n\n🌱 <b>Главное правило: живой разговор важнее урока</b>\n\nЕсли история зацепила ребёнка, если у него сразу появились свои вопросы, если вы разговорились — идите за этим разговором. Вопросы в уроке нужны, чтобы помочь начать, а не чтобы пройти их все по порядку. Можно уйти в сторону, можно не дойти до конца: хороший разговор ценнее пройденного урока.\n\nА после разговора, когда будет время, загляните в «Подробнее для родителей» и «Подробнее о методе»: там философы, книги и приёмы, которые помогут в следующий раз.':
        "🎯 <b>If you go through all the lessons</b>\n\n<b>Your child will learn</b> to explain why they think what they think, to find examples and notice where a thought doesn't hold, to listen to another opinion and answer objections — and to ask their own questions.\n\n<b>You will learn</b> to lead a conversation without a script, to ask questions instead of giving answers, and not to judge your child's answer but to help them think further.\n\n🌱 <b>The main rule: a live conversation matters more than the lesson</b>\n\nIf the story caught your child, if they had their own questions straight away, if you got talking — follow that conversation. The questions in the lesson are there to help you start, not to be ticked off in order. You can go off on a tangent, you can stop before the end: a good conversation is worth more than a finished lesson.\n\nAnd after the conversation, when you have time, look at “More for parents” and “More about the method”: there you'll find philosophers, books and techniques that will help next time.",
    '📖 Откуда этот метод':
        '📖 Where this method comes from',
    '<b>Повторите и уточните.</b> Перескажите своими словами то, что объяснил ребёнок, и спросите: «Я правильно понимаю?»':
        '<b>Restate and check.</b> Say in your own words what your child explained and ask: “Do I understand you right?”',
    'Следующий вопрос ➡️':
        'Next question ➡️',
    'Выберите урок:':
        'Choose a lesson:',
    'рус.':
        'Russian',
    'англ.':
        'English',
    'без слов':
        'no words',
    '📖 Открыть альбом':
        '📖 Open the album',
    'Здорово! Если ребёнок сказал что-то, что хочется сохранить, — запишите это кнопкой выше.\n\nСледующий разговор можно через несколько дней: регулярность важнее, чем длина.':
        "Wonderful! If your child said something you'd like to keep, write it down with the button above.\n\nThe next conversation can be in a few days: regularity matters more than length.",
    'Попробуйте в другой день задать только главный вопрос и просто послушать.':
        'Try another day asking only the main question and just listening.',
    'Пересказать ответ':
        'Restate the answer',
    'Прежде чем идти дальше, повторите мысль ребёнка своими словами: «Ты говоришь, что…» — и проверьте: «Так?» Бот подскажет, как пересказать каждый ответ.':
        "Before moving on, repeat your child's thought in your own words: “You're saying that…” — and check: “Right?” The bot will suggest how to restate each answer.",
    'Так ребёнок слышит, что его поняли, а не оценили, и сам замечает, что именно сказал.':
        'This way your child hears that they were understood rather than judged, and notices what exactly they said.',
    'Спросить «почему?»':
        'Ask “why?”',
    'После ответа ребёнка спросите: «А почему ты так думаешь?» — и подождите. Когда ребёнок назовёт причину, спросите «почему?» ещё раз: бот подскажет второй вопрос к каждому ответу. Готовая реплика в этом уроке — запасная.':
        'After your child answers, ask: “Why do you think so?” — and wait. When your child gives a reason, ask “why?” once more: the bot will suggest a second question for each answer. The ready-made line in this lesson is a spare.',
    'Причина, которую ребёнок нашёл сам, — это и есть рассуждение. Готовую он просто запомнит.':
        'A reason your child found on their own is reasoning. A ready-made one they will simply memorise.',
    'Попросить пример':
        'Ask for an example',
    'Когда ребёнок говорит что-то общее — «всегда», «никогда», «все», — спросите: «А можешь привести пример?» или «А бывает, что не так?» В этом уроке бот подскажет пример к каждому ответу — если ребёнок свой не вспомнит.':
        "When your child says something general — “always”, “never”, “everyone” — ask: “Can you give an example?” or “Is it ever not like that?” In this lesson the bot will suggest an example for each answer, in case your child can't think of one.",
    'Пример показывает, что ребёнок имел в виду, а случай «не так» проверяет мысль на прочность.':
        "An example shows what your child meant, and a case where it's “not like that” tests the thought.",
    'Найти возражение':
        'Find an objection',
    'Спросите: «А кто мог бы с тобой не согласиться? Что бы он сказал?» Бот подскажет возражение к каждому ответу, а в конце урока — как возражал бы философ. Готовые реплики в этом уроке спрятаны: откройте их, если понадобятся.':
        'Ask: “Who might disagree with you? What would they say?” The bot will suggest an objection for each answer, and at the end of the lesson, how a philosopher would object. The ready-made lines in this lesson are hidden: open them if you need them.',
    'Мысль становится крепче, когда её проверили чужим возражением, а не только согласием.':
        "A thought grows stronger when it has been tested by someone else's objection, not only by agreement.",
    'Философская практика начинается не со спора, а с понимания: прежде чем спорить с мыслью, её нужно услышать. И взрослые, и дети часто сами не замечают, что именно сказали, — пересказ помогает это увидеть.':
        "Philosophical practice begins not with arguing but with understanding: before you argue with a thought, you need to hear it. Adults and children alike often don't notice what exactly they said — restating helps them see it.",
    'Ребёнок поправляет ваш пересказ: «Нет, не так!» Это хороший знак: он следит за своей мыслью.':
        "Your child corrects your restatement: “No, that's not it!” This is a good sign: they are keeping track of their own thought.",
    'Одно из главных умений мышления — давать основания, то есть объяснять, почему ты так думаешь. Мнение без причины — это ещё не мысль, а только ответ.':
        "One of the main thinking skills is giving reasons — explaining why you think what you think. An opinion without a reason isn't a thought yet, only an answer.",
    'Ребёнок сам начинает говорить «потому что…», не дожидаясь вопроса.':
        'Your child starts saying “because…” without waiting to be asked.',
    'Пример — мост между общей мыслью и жизнью. Он показывает, что человек имел в виду. А пример, где всё не так, — контрпример — проверяет, всегда ли мысль верна.':
        'An example is a bridge between a general thought and life. It shows what a person meant. And an example where it all goes the other way — a counterexample — tests whether the thought is always true.',
    'Ребёнок начинает говорить «бывает, но не всегда» или «кроме…».':
        'Your child starts saying “sometimes, but not always” or “except…”.',
    'Мысль крепнет, когда её проверяют чужой точкой зрения: нужно представить того, кто не согласен, и ответить ему. Если после этого мысль изменилась, это не поражение, а работа мышления.':
        "A thought grows stronger when it is tested against someone else's point of view: you imagine someone who disagrees and answer them. If the thought changes after that, it isn't a defeat — it's thinking at work.",
    'Ребёнок сам говорит «а кто-то сказал бы…» — или меняет мысль и объясняет почему.':
        'Your child says “but someone might say…” on their own — or changes their mind and explains why.',
    'Спросите «почему?» ещё раз — к причине, которую назвал ребёнок.':
        'Ask “why?” once more — about the reason your child gave.',
    'Так ответ становится рассуждением: ребёнок объясняет не только что он думает, но и почему это важно.':
        "That's how an answer becomes reasoning: your child explains not only what they think but why it matters.",
    'Попросите пример:':
        'Ask for an example:',
    'Найдите возражение:':
        'Find an objection:',
    '\n<i>Так ребёнок слышит, что его поняли, а не оценили, и сам замечает, что именно сказал.</i>':
        '\n<i>This way your child hears that they were understood rather than judged, and notices what exactly they said.</i>',
    '5–8 лет  ·  Первые вопросы':
        'Ages 5–8  ·  First questions',
    '9–12 лет  ·  Глубже':
        'Ages 9–12  ·  Going deeper',
    'Если вы здесь впервые, лучше начать с первого урока: умения ведущего идут по порядку.\n\n':
        "If you're here for the first time, it's best to start with the first lesson: the facilitator's skills build in order.\n\n",
    '📖 <b>Прочитайте ребёнку вслух</b>':
        '📖 <b>Read this aloud to your child</b>',
    '<b>О чём мы думали:</b>\n':
        '<b>What we thought about:</b>\n',
    '✍️ Записать, что сказал ребёнок':
        '✍️ Write down what your child said',
    '🤔 <b>А кто мог бы с этим не согласиться? Что бы он сказал?</b>\n\n':
        '🤔 <b>Who might disagree with this? What would they say?</b>\n\n',
    ', есть русские субтитры':
        ', with Russian subtitles',
    '📚 <b>Подробнее для родителей</b>':
        '📚 <b>More for parents</b>',
    '\n\n🎁 Запишите, что сказал ребёнок, — и бот пришлёт открытку с его мыслью. Собрано открыток: {have} из {need}.':
        '\n\n🎁 Write down what your child said, and the bot will send you a postcard with their thought. Postcards collected: {have} of {need}.',
    '✨ Открытка № {n}':
        '✨ Postcard No. {n}',
    '⏰ Напомнить через два дня':
        '⏰ Remind me in two days',
    '⏰ Хорошо, напомню через два дня — один раз.\n\nМаленькая привычка работает лучше большой: пять минут разговора за ужином — уже достаточно.':
        "⏰ Fine, I'll remind you in two days — just once.\n\nA small habit works better than a big one: five minutes of conversation over dinner is already enough.",
    'Повторите ответ ребёнка его словами или чуть короче: «Ты говоришь, что…»':
        "Repeat your child's answer in their words or a bit shorter: “You're saying that…”",
    'Проверьте: «Так?» — и дайте ребёнку себя поправить.':
        'Check: “Right?” — and let your child correct you.',
    'Если ответ длинный, спросите: «А если сказать это одной фразой?»':
        'If the answer is long, ask: “What if you said it in one sentence?”',
    'Не добавляйте в пересказ свою мысль: «Ты говоришь, что… и это правильно».':
        "Don't add your own thought to the restatement: “You're saying that… and that's right.”",
    'Не хвалите и не оценивайте ответ. «Молодец» звучит приятно, но ребёнок быстро понимает, какой ответ вам нравится, и начинает угадывать.':
        "Don't praise or grade the answer. “Well done” sounds nice, but your child quickly works out which answer you like and starts guessing.",
    'Спрашивайте «А почему ты так думаешь?» после любого ответа — и того, с которым согласны, и того, с которым нет. Иначе ребёнок решит, что «почему» значит «ты ошибся».':
        "Ask “Why do you think so?” after any answer — both the ones you agree with and the ones you don't. Otherwise your child will decide that “why” means “you got it wrong”.",
    'Подождите. Пауза в пять–десять секунд — это нормально.':
        'Wait. A pause of five to ten seconds is normal.',
    'Если причина названа, можно спросить ещё раз: «А почему это важно?»':
        'Once a reason is given, you can ask again: “And why does that matter?”',
    'Не подсказывайте причину сразу: сначала дайте ребёнку поискать её самому.':
        "Don't hint at the reason straight away: first let your child look for it themselves.",
    'Не спорьте с причиной — сначала перескажите её.':
        "Don't argue with the reason — restate it first.",
    'Ловите общие слова: «всегда», «никогда», «все», «никто». После них спрашивайте: «А можешь привести пример?»':
        'Listen for general words: “always”, “never”, “everyone”, “no one”. After them, ask: “Can you give an example?”',
    'Потом: «А бывает, что не так?»':
        'Then: “Is it ever not like that?”',
    'Если пример не находится, предложите свой и спросите, подходит ли он.':
        'If no example comes, offer your own and ask whether it fits.',
    'Не превращайте контрпример в ловушку: «Вот видишь, ты ошибся!» Если ребёнок нашёл случай «не так», он не проиграл, а уточнил мысль.':
        "Don't turn a counterexample into a trap: “See, you were wrong!” If your child found a case where it's “not like that”, they didn't lose — they sharpened the thought.",
    '«А кто мог бы с тобой не согласиться? Что бы он сказал?»':
        '“Who might disagree with you? What would they say?”',
    '«А что ты ему скажешь?»':
        '“And what would you say to them?”',
    'Если ребёнок не может придумать возражение, предложите своё — и честно выслушайте ответ.':
        "If your child can't think of an objection, offer your own — and honestly listen to the reply.",
    'Не выдавайте возражение за правильный ответ: это проверка, а не приговор.':
        "Don't present the objection as the right answer: it's a test, not a verdict.",
    'Не обязательно приходить к согласию. Честное «мы так и не решили» — тоже хороший конец разговора.':
        "You don't have to reach agreement. An honest “we didn't decide” is a good ending to a conversation too.",
    '<b>Как понять, что получается</b>':
        "<b>How to tell it's working</b>",
    '2️⃣ <b>Повторите и уточните.</b> Перескажите своими словами то, что объяснил ребёнок, и спросите: «Я правильно понимаю?»':
        '2️⃣ <b>Restate and check.</b> Say in your own words what your child explained and ask: “Do I understand you right?”',
    '<b>Попросите раскрыть ответ:</b> «{q}»':
        '<b>Ask them to open up the answer:</b> “{q}”',
    '⬅️ Назад':
        '⬅️ Back',
    '📖 <b>Прочитайте ребёнку вслух:</b>':
        '📖 <b>Read this aloud to your child:</b>',
    '<i>Отвечать сразу не нужно — можно подумать вместе в другой раз.</i>':
        '<i>No need to answer right away — you can think about it together another time.</i>',
    '💬 <b>Вопрос на потом:</b>':
        '💬 <b>A question for later:</b>',
    '<b>Кто из философов думал об этом:</b>':
        '<b>Philosophers who thought about this:</b>',
    '📚 Подробнее для родителей':
        '📚 More for parents',
    '🏠 Главное меню':
        '🏠 Main menu',
    '🤔 <b>А вот возражение:</b>':
        '🤔 <b>Here is an objection:</b>',
    '<b>А что ты на это скажешь?</b>\n':
        '<b>And what do you say to that?</b>\n',
    ', есть русская автоозвучка':
        ', with Russian auto-dubbing',
    '<b>Философы, которые думали об этом</b>':
        '<b>Philosophers who thought about this</b>',
    '📚 <b>Что ещё почитать на эту тему</b>\n':
        '📚 <b>More to read on this theme</b>\n',
    'Эти книги задают тот же вопрос — для другого вечера.\n':
        'These books ask the same question — for another evening.\n',
    '📚 <b>Чем можно заменить историю</b>\n':
        '📚 <b>What can replace the story</b>\n',
    'Эти книги задают тот же вопрос. Прочитайте любую — и возвращайтесь к кнопке «К вопросу».\n':
        'These books ask the same question. Read any of them — and come back to the “To the question” button.\n',
    'Я понимаю только кнопки и команды 🙂\n\nНажмите «Начать разговор» или отправьте /start.':
        'I only understand buttons and commands 🙂\n\nTap “Start a conversation” or send /start.',
    'Это сообщение устарело. Отправьте /start, чтобы начать заново.':
        'This message is out of date. Send /start to begin again.',
    'вне урока':
        'outside a lesson',
    'До встречи! 🦉 Напишите /start, чтобы начать заново.':
        'See you! 🦉 Send /start to begin again.',
    '🎨 Другой стиль':
        '🎨 Another style',
    '👧 Другой ребёнок':
        '👧 Another child',
    '🎉 <b>Пять мыслей собраны!</b>\n\nКак и обещала, дарю вам место в мини-группе — № {seat} из {seats}. Нажмите кнопку, чтобы я знала, когда и для кого собирать группу.':
        '🎉 <b>Five thoughts collected!</b>\n\nAs promised, here is your place in the mini-group — No. {seat} of {seats}. Tap the button so I know when and for whom to put the group together.',
    '🎁 Открытка {n} из {need}. Ещё {left} — и место в мини-группе со мной ваше.':
        '🎁 Postcard {n} of {need}. {left} more — and a place in the mini-group with me is yours.',
    'Места в мини-группе пока закончились 🙏':
        'The places in the mini-group are all taken for now 🙏',
    'Открыток пока нет. После урока нажмите «Записать, что сказал ребёнок» — и бот пришлёт открытку с его мыслью.':
        'No postcards yet. After a lesson, tap “Write down what your child said” — and the bot will send a postcard with their thought.',
    'Короткие ответы — это нормально, особенно в первых разговорах.\n\nВ следующий раз дайте ребёнку подольше подумать после вопроса, а потом попробуйте уточнить, о чём он думает: «Что ты имеешь в виду?», «Почему ты так думаешь?», «Можешь привести пример?»\n\nЕсли ребёнок говорит «не знаю», попробуйте дать свой вариант ответа и спросить: «А ты как думаешь, так может быть?»\n\nЕщё можно нажать кнопку <b>{stuck}</b>: там подсказки и вопросы, которые помогут разговорить ребёнка. Она есть и под вопросами урока.':
        "Short answers are normal, especially in the first conversations.\n\nNext time, give your child a little longer to think after the question, and then try to find out what they're thinking: “What do you mean?”, “Why do you think so?”, “Can you give an example?”\n\nIf your child says “I don't know”, try offering your own answer and asking: “What do you think — could it be like that?”\n\nYou can also tap <b>{stuck}</b>: there are hints and questions there to help your child open up. It is also under the lesson's questions.",
    'Попробуйте мини-версию: в другой день, за ужином или по дороге, задайте только один вопрос — <b>«{thought}»</b> — и просто послушайте.':
        'Try a mini-version: another day, over dinner or on the way somewhere, ask just one question — <b>“{thought}”</b> — and simply listen.',
    'Мини-версия — один вопрос за ужином или по дороге:\n<b>«{thought}»</b>\n\n':
        'A mini-version — one question over dinner or on the way somewhere:\n<b>“{thought}”</b>\n\n',
    'А если есть время на целый урок — следующий: «{title}».':
        'And if you have time for a whole lesson, the next one is “{title}”.',
    '🎓 Подробнее о методе':
        '🎓 More about the method',
    '<i>Если ребёнок молчит, пример рассуждения (нажмите, чтобы открыть):</i>':
        '<i>If your child goes quiet, an example of reasoning (tap to reveal):</i>',
    'очему':
        'hy',
    'Спросите «почему?» — к тому, что объяснил ребёнок.':
        'Ask “why?” — about what your child explained.',
    '<b>Потом спросите:</b>':
        '<b>Then ask:</b>',
    'Продолжить':
        'Continue',
    'Подождите. Потом:':
        'Wait. Then:',
    'Уроки для этой группы пока готовятся 🚧':
        'Lessons for this group are still being prepared 🚧',
    '📚 <b>{group}</b> ({age} лет)':
        '📚 <b>{group}</b> (ages {age})',
    'Подождите ответа. Потом:':
        'Wait for the answer. Then:',
    '✍️ Записать ответ':
        '✍️ Write down the answer',
    'Сегодня мы обсуждали: {theme}.':
        'Today we talked about: {theme}.',
    '🙋 <b>Спросите напоследок:</b>':
        '🙋 <b>Ask at the end:</b>',
    '🎓 Хочу записать ребёнка в группу':
        "🎓 I'd like to sign my child up for a group",
    '<b>Современные применения</b>\n':
        '<b>Where this shows up today</b>\n',
    '<b>Что почитать</b>\n':
        '<b>What to read</b>\n',
    '<b>Что ещё почитать с ребёнком</b>\n':
        '<b>What else to read with your child</b>\n',
    '🎥 <b>Видео</b>\n':
        '🎥 <b>Video</b>\n',
    'Пока я умею сохранять только текст. Напишите, пожалуйста, одним сообщением.':
        'For now I can only save text. Please write it in one message.',
    'Пока ничего не записано.\n\nВ конце урока есть кнопка «Записать, что сказал ребёнок» — или отправьте /note в любой момент.':
        'Nothing written down yet.\n\nAt the end of a lesson there is a “Write down what your child said” button — or send /note at any time.',
    'Удалить все ваши данные? Вернуть их будет нельзя.':
        "Delete all your data? It can't be brought back.",
    'Что-то пошло не так 😕\n\nОтправьте /start, чтобы начать заново — разговор продолжится с начала урока.':
        'Something went wrong 😕\n\nSend /start to begin again — the conversation will pick up from the start of the lesson.',
    '🎁 Записаться в группу':
        '🎁 Sign up for the group',
    'Не поняла имя 🙂 ':
        "I didn't catch the name 🙂 ",
    'Продолжим урок 👇':
        "Let's go on with the lesson 👇",
    'Записала: «{text}». Напишу вам лично, когда соберётся группа 🦉':
        "Noted: “{text}”. I'll write to you personally when the group comes together 🦉",
    'Пройдено: {done} из {total}':
        'Done: {done} of {total}',
    '🧭 <b>Настройка на разговор</b>':
        '🧭 <b>Getting ready for the conversation</b>',
    'Отлично!':
        'Well done!',
    'Записала. Всего у вас сохранено ответов: {total}.\n\nПосмотреть — /notes':
        'Saved. Answers saved so far: {total}.\n\nTo see them — /notes',
    '✍️ Ваши записи — {n}':
        '✍️ Your notes — {n}',
    '…показаны последние 20 из {n}.':
        '…showing the last 20 of {n}.',
    'Готово, ваши данные удалены.\n\nЕсли снова нажать /start, бот начнёт с чистого листа.':
        'Done, your data has been deleted.\n\nIf you tap /start again, the bot will start from a clean slate.',
    'Хорошо, всё осталось как было.':
        'OK, everything stays as it was.',
    'Ваш альбом мыслей: открыток {n}.':
        'Your album of thoughts: {n} postcards.',
    'Завершить урок 🎯':
        'Finish the lesson 🎯',
    '🔔 Следующий урок: {title}':
        '🔔 Next lesson: {title}',
    'Начать разговор':
        'Start a conversation',
    'Как это работает':
        'How it works',
    'Что спросить, если разговор ушёл в сторону':
        'What to ask if the conversation drifts',
    'Если ребёнок говорит «не знаю»':
        "If your child says “I don't know”",
    'Откуда этот метод':
        'Where this method comes from',
    'Записать, что сказал ребёнок':
        'Write down what your child said',
    'Мои записи':
        'My notes',
    'Альбом мыслей ребёнка':
        "Your child's album of thoughts",
    'Что хранит бот и как это удалить':
        'What the bot stores and how to delete it',
    '<b>Чего избегать</b>':
        '<b>What to avoid</b>',
    'К вопросу ➡️':
        'To the question ➡️',
    '🗑 Удалить мои данные':
        '🗑 Delete my data',
    'Открыть':
        'Open',
    'Занятия с автором бота':
        'Classes with the author of the bot',
    '👉 Выбрать возраст':
        '👉 Choose an age',
    '🎨 Открыть приложение':
        '🎨 Open the app',
    'Тема: {theme}  ·  {minutes} минут':
        'Theme: {theme}  ·  {minutes} minutes',
    'Да, удалить':
        'Yes, delete',
    'Нет, оставить':
        'No, keep it',
    '💬 Заниматься в чате':
        '💬 Use the chat',
    '<b>Как это делать</b>':
        '<b>How to do it</b>',
    '🇬🇧 English version':
        '🇷🇺 Русская версия',
    'Спасибо, заявка сохранена: «{text}»\n\nВам напишут лично, когда соберётся группа под ваше время.':
        "Thank you, your request is saved: “{text}”\n\nYou'll get a personal message when a group comes together at a time that suits you.",
    '🎓 <b>{name} — подробнее о методе</b>':
        '🎓 <b>{name} — more about the method</b>',
    'ПЯТЬ МЫСЛЕЙ СОБРАНЫ':
        'FIVE THOUGHTS COLLECTED',
    'Место в мини-группе с автором — ваше':
        "A place in the author's mini-group is yours",
    'НА ВОПРОС':
        'THE QUESTION',
    '№ {seat} из {seats}':
        'No. {seat} of {seats}',
    # card styles: cards.STYLE_NAMES, passed through _() in album.py
    'Тёмная':
        'Dark',
    'Бумага':
        'Paper',
}

RU_ONLY: set[str] = {
    'без имени',
    '📊 Сводка',
    '🪜 Где уходят (семей: начали → ответили → завершение → до конца):',
    'Как прошло (🔥 / 🙂 / 😕):',
    'Чаще всего доходят до конца:',
    ' ⛔️ заблокировал',
    'ещё не ответили',
}
