#!/usr/bin/env python3
"""books.json 의 빈 field(분야)를 잠수네 분야 체계에 맞게 채우고, 영어책에는 kind(종류)를 붙입니다.

사용
  python3 tools/classify_fields.py --dry-run    # 통계·검토용 리포트만
  python3 tools/classify_fields.py              # data/books.json / data/books.js 갱신

분류 순서
  1) 같은 책(제목·저자)이 이미 분야가 있는 목록에 있으면 그 분야를 그대로 가져온다.
  2) 시리즈 규칙(잠수네 시리즈 이름 → 분야)
  3) 제목·저자 키워드 규칙
  4) 카테고리·단계 기본값
"""
import argparse
import collections
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOOKS_JSON = os.path.join(ROOT, 'data', 'books.json')
BOOKS_JS = os.path.join(ROOT, 'data', 'books.js')
REPORT = os.path.join(ROOT, 'data', 'fields_report.json')
OVERRIDES = os.path.join(ROOT, 'tools', 'field_overrides.json')

# 잠수네 분야 체계 (기존 5,932권에 쓰인 값)
ALLOWED = {
    '문학/국내창작', '문학/외국창작', '문학/시·동요·글모음', '문학/국내옛이야기·고전',
    '문학/외국옛이야기·고전', '문학/역사동화·소설', '문학/과학동화·소설',
    '그림책/국내창작', '그림책/외국창작', '그림책/국내옛이야기·명작', '그림책/외국옛이야기·명작',
    '그림책/사회', '그림책/과학', '그림책/수학', '그림책/철학', '그림책/학습·인지',
    '그림책/예술', '그림책/시·동요',
    '과학/생물', '과학/과학종합', '과학/지학', '과학/환경·생태', '과학/인체', '과학/물리',
    '과학/화학', '과학/컴퓨터·코딩',
    '사회/한국문화', '사회/사회종합', '사회/인문·철학', '사회/지리·환경', '사회/경제·정치',
    '사회/세계역사', '사회/세계위인·인물', '사회/한국위인·인물', '사회/한국역사', '사회/세계문화',
    '수학/수학동화·소설', '수학/수학사·수학자', '수학/수학심화', '수학/원리이해', '수학/퍼즐·퀴즈',
    '학습/진로·자기계발', '학습/상식', '학습/국어', '학습/성교육', '학습/글쓰기·말하기',
    '학습/건강·안전', '학습/책읽기·책만들기', '학습/한자',
    '예체능/미술', '예체능/음악', '예체능/예술종합', '예체능/스포츠',
    '챕터북/모험·판타지', '챕터북/유머',
}

BEST_CATS = {'리더스 베스트', '그림책같은리더스 베스트', '그림책 베스트', '챕터북 베스트',
             '소설 베스트', '지식책 베스트'}
EN_CATS = {'우리집책장 영어책', '영책베스트 J1-J5'}

KIND_OF_CAT = {
    '리더스 베스트': '리더스',
    '그림책같은리더스 베스트': '그림책같은리더스',
    '그림책 베스트': '그림책',
    '챕터북 베스트': '챕터북',
    '소설 베스트': '소설',
    '지식책 베스트': '지식책',
}


def clean_field(f):
    f = (f or '').strip()
    f = re.sub(r'※.*$', '', f).strip()
    return f


def norm(s):
    s = (s or '').lower().replace('\xa0', ' ')
    s = re.sub(r'\(.*?\)|\[.*?\]|（.*?）', '', s)
    s = re.sub(r'[^0-9a-z가-힣]', '', s)
    return s


def is_english(b):
    if (b.get('category') or '') in (EN_CATS | BEST_CATS):
        return True
    t = b.get('title') or ''
    return bool(re.search(r'[A-Za-z]{2}', t)) and not re.search(r'[가-힣]', t)


KOREAN_HISTORY_PEOPLE = (
    '세종', '이순신', '안중근', '유관순', '장영실', '정약용', '김구', '방정환', '윤동주', '허준',
    '이이', '율곡', '퇴계', '광개토', '을지문덕', '강감찬', '최영', '정조', '영조', '숙종',
    '김정호', '박지원', '정선', '신사임당', '김만덕', '전봉준', '김옥균', '안창호', '한용운',
    '김대건', '장기려', '조영래', '최재천', '손흥민', '정승제', '김대식', '이국종',
)

# ---------------------------------------------------------------- 시리즈 규칙
# (정규식, 분야) — series 문자열과 제목에 차례로 적용
SERIES_RULES = [
    # ---- 우리집책장 한글책
    (r'이야기\s*꽃할망|옛이야기\s*그림책|까치\s*호랑이', '그림책/국내옛이야기·명작'),
    (r'힘찬\s*유사사기|삼국사기|삼국유사|솔루토이\s*한국사|용선생.*한국사|한국사', '사회/한국역사'),
    (r'솔루토이\s*지리|세계\s*다글리|꼬마\s*다글리', '사회/지리·환경'),
    (r'역지사지\s*세계문화', '사회/세계문화'),
    (r'용선생이\s*간다', '사회/세계문화'),
    (r'마주\s*보는\s*세계사|용선생.*세계사|그림으로\s*보는\s*세계사', '사회/세계역사'),
    (r'솔루토이\s*위인', '사회/한국위인·인물'),
    (r'프뢰벨\s*명작|프뢰벨\s*세계명작|베스트\s*이솝|그리스\s*로마\s*신화|그리스로마신화', '그림책/외국옛이야기·명작'),
    (r'프뢰벨\s*인성', '그림책/국내창작'),
    (r'내\s*친구\s*과학공룡|솔루토이\s*과학|수\+\s*과학|수\s*\+\s*과학|선생님도\s*놀란\s*과학', '과학/과학종합'),
    (r'프뢰벨\s*생생다큐|에그박사', '과학/생물'),
    (r'내\s*친구\s*수학공룡|마우스\s*매스', '수학/수학동화·소설'),
    (r'선생님도\s*놀란\s*수학', '수학/원리이해'),
    (r'베토벤\s*음악동화', '예체능/음악'),
    (r'키라의\s*박물관\s*여행', '예체능/미술'),
    (r'한걸음\s*먼저\s*사회탐방|선생님도\s*놀란\s*초등사회', '사회/사회종합'),
    (r'술술이\s*책방', '문학/국내창작'),
    (r'물\s*아저씨\s*과학', '그림책/과학'),
    (r'마이\s*리틀\s*경제', '사회/경제·정치'),
    (r'바바파파', '그림책/외국창작'),
    (r'테마동화', '그림책/외국창작'),
    (r'풍덩책놀이터', '그림책/외국창작'),
    (r'좋은\s*언어', '학습/국어'),
    (r'익사이팅북스', '문학/외국창작'),
    (r'신나는\s*교과\s*체험학습', '학습/상식'),
    (r'똥볶이\s*할멈', '문학/국내창작'),
    # ---- 영어책 (리더스·챕터북 계열)
    (r'oxford\s*reading\s*tree|\[ort\]|ort\b', '그림책/외국창작'),
    (r'sight\s*word', '그림책/학습·인지'),
    (r'songbirds|decode\s*and\s*develop|first\s*little\s*readers|buddy\s*readers|learn\s*to\s*read', '그림책/외국창작'),
    (r'berenstain', '그림책/외국창작'),
    (r'nate\s*the\s*great', '챕터북/모험·판타지'),
    (r'magic\s*tree\s*house(?!.*research|.*fact)', '챕터북/모험·판타지'),
    (r'magic\s*tree\s*house.*(research|fact)', '과학/과학종합'),
    (r'my\s*weird\s*school', '챕터북/유머'),
    (r'captain\s*underpants', '챕터북/유머'),
    (r'horrid\s*henry', '챕터북/유머'),
    (r'judy\s*moody|junie\s*b|wayside|big\s*nate|tom\s*gates|timmy\s*failure|garfield|'
    r'katie\s*kazoo|ready,?\s*freddy|black\s*lagoon|roscoe\s*riley|horrible\s*harry|'
    r'daisy\s*and\s*the\s*trouble|bad\s*kitty|dory|stink|spongebob|complaints?', '챕터북/유머'),
    (r'\bstink\b', '챕터북/유머'),
    (r'owl\s*diaries', '챕터북/모험·판타지'),
    (r'magic\s*school\s*bus', '과학/과학종합'),
    (r'usborne\s*first\s*reading', '그림책/외국옛이야기·명작'),
    (r'usborne\s*very\s*first\s*reading', '그림책/학습·인지'),
    (r'usborne\s*young\s*reading.*인물', '사회/세계위인·인물'),
    (r'usborne\s*young\s*reading', '문학/외국옛이야기·고전'),
    (r'amelia\s*bedelia', '챕터북/유머'),
    (r'frog\s*and\s*toad', '그림책/외국창작'),
    (r'eloise', '챕터북/유머'),
    (r'robin\s*hill\s*school|arthur\s*starter', '그림책/외국창작'),
    (r'spongebob', '챕터북/유머'),
    (r'treehouse', '챕터북/모험·판타지'),
    (r'project\s*x', '챕터북/모험·판타지'),
    (r'branches.*(monkey\s*me|boris|princess\s*pink|missy)', '챕터북/유머'),
    (r'branches.*magic\s*school\s*bus', '과학/과학종합'),
    (r'branches', '챕터북/모험·판타지'),
    (r'geronimo\s*stilton|thea\s*stilton|creepella', '챕터북/모험·판타지'),
    (r'rainbow\s*magic|fairy|magical|magic\s*kitten|magic\s*ballerina|charmseekers|secret\s*mermaid', '챕터북/모험·판타지'),
    (r'time\s*chronicles', '챕터북/모험·판타지'),
    (r'horrible\s*history|dead\s*famous|terry\s*deary', '사회/세계역사'),
    (r'horrible\s*science', '과학/과학종합'),
    (r'horrible\s*geography', '사회/지리·환경'),
    (r'murderous\s*maths', '수학/퍼즐·퀴즈'),
    (r'who\s*was\?|who\s*is\?|ordinary\s*people|famous\s*people|childhood\s*of\s*famous', '사회/세계위인·인물'),
    (r'where\s*is\?', '사회/지리·환경'),
    (r'what\s*was\?', '사회/세계역사'),
    (r'national\s*geographic|scholastic\s*science|let\'s\s*read\s*and\s*find\s*out|science\s*works|i\s*wonder\s*why|dk\s*readers', '과학/과학종합'),
    (r'mathstart|math\s*adventure|math\s*curse|mouse\s*math', '수학/수학동화·소설'),
    (r'greatest\s*artists', '예체능/미술'),
    (r'greatest\s*composers', '예체능/음악'),
    (r'story\s*of\s*the\s*world', '사회/세계역사'),
    (r'this\s*is\s*시리즈', '사회/지리·환경'),
    (r'katie\s*collection|art\s*adventure', '예체능/미술'),
    (r'gail\s*gibbons.*사회|loreen\s*leedy.*사회|see\s*inside.*사회', '사회/사회종합'),
    (r'gail\s*gibbons|loreen\s*leedy|robert\s*e\.\s*wells|sam\'s\s*science', '과학/과학종합'),
    (r'berenstain.*science', '과학/과학종합'),
    (r'who\s*would\s*win|what\s*if\s*you\s*had\s*animal|extreme\s*animals', '과학/생물'),
    (r'my\s*pop-up\s*body|blood\s*and\s*goo|bones|chewy', '과학/인체'),
    (r'horrible\s*geography', '사회/지리·환경'),
    (r'philosophy\s*files', '사회/인문·철학'),
    (r'first\s*greek\s*myths|d\'aulaires', '그림책/외국옛이야기·명작'),
    (r'cat\s*in\s*the\s*hat\'s\s*learning', '과학/과학종합'),
]

# ---------------------------------------------------------------- 제목 키워드
# 낱말 단위(토큰이 그 낱말로 시작)로만 맞춘다 — '잔소리'가 '소리'로 걸리는 식의 오분류를 막는다.
KO_RULES = [
    (['위인', '인물전'], '사회/세계위인·인물'),
    (['옛이야기', '전래동화', '전래', '설화', '민담', '이솝우화', '신화', '명작동화'],
     '그림책/국내옛이야기·명작'),
    (['수학', '분수', '소수', '도형', '그래프', '확률', '통계', '구구단', '연산', '곱셈', '나눗셈',
      '약수', '배수', '각도', '단위', '들이', '숫자', '수학자', '피타고라스', '오일러', '가우스'],
     '수학/수학동화·소설'),
    (['인체', '몸속', '뼈', '뇌', '혈액', '심장', '소화', '세균', '바이러스', '면역', '유전자',
      '유전', '피부', '치아', '미생물', '기생충'], '과학/인체'),
    (['우주', '행성', '태양', '화산', '지진', '날씨', '기후', '암석', '광물', '화석', '빙하',
      '천체', '블랙홀', '은하', '운석', '지층', '태풍'], '과학/지학'),
    (['환경', '오염', '쓰레기', '재활용', '플라스틱', '생태', '멸종', '온난화', '미세먼지',
      '탄소'], '과학/환경·생태'),
    (['화학', '원소', '주기율', '주기율표', '분자', '원자', '물질', '산소', '수소', '용액'],
     '과학/화학'),
    (['물리', '전기', '자석', '중력', '온도', '마찰', '도르래', '속도', '부력'],
     '과학/물리'),
    (['코딩', '컴퓨터', '인공지능', '로봇', '프로그래밍', '알고리즘', '인터넷', '메타버스'],
     '과학/컴퓨터·코딩'),
    (['곤충', '곤충도감', '동물도감', '도감', '백과', '생물', '식물', '조류', '포유류',
      '파충류', '양서류', '진화', '적응', '서식지', '철새'], '과학/생물'),
    (['과학', '실험', '발명', '과학자', '탐구', '관찰', '원리'], '과학/과학종합'),
    (['한국사', '조선', '고구려', '백제', '신라', '가야', '삼국', '고려', '임진왜란', '일제',
      '독립운동', '문화재', '궁궐', '왕조', '유물', '고분', '독도', '세종대왕', '이순신',
      '안중근', '유관순', '장영실', '정약용', '김구', '방정환', '윤동주', '허준', '광개토',
      '을지문덕', '강감찬', '정조', '김정호', '박지원', '신사임당', '전봉준', '안창호',
      '한용운', '김대건', '장기려', '조영래'], '사회/한국위인·인물'),
    (['세계사', '로마', '중세', '근대', '혁명', '세계대전', '나치', '히틀러', '이집트',
      '메소포타미아', '마야', '잉카', '실크로드', '대항해'], '사회/세계역사'),
    (['지리', '지도', '세계문화', '대륙', '적도', '위도', '경도'], '사회/지리·환경'),
    (['경제', '세금', '투자', '금융', '은행', '무역', '소비', '저축', '용돈', '정치', '선거',
      '민주', '인권', '노동', '미디어', '뉴스', '통일', '헌법', '재판', '투표'],
     '사회/경제·정치'),
    (['한국문화', '한복', '한옥', '김치', '명절', '세시', '탈춤', '판소리', '예절'],
     '사회/한국문화'),
    (['사회', '시민', '공동체'], '사회/사회종합'),
    (['철학', '인문', '정의', '평화', '다양성', '존중'], '사회/인문·철학'),
    (['미술', '화가', '명화', '조각', '색연필', '크레용', '디자인'], '예체능/미술'),
    (['음악', '오케스트라', '피아노', '바이올린', '첼로', '드럼', '악기', '오페라', '작곡'],
     '예체능/음악'),
    (['축구', '야구', '농구', '태권도', '수영', '마라톤', '올림픽', '체육', '스포츠', '티볼',
      '배구', '피겨'], '예체능/스포츠'),
    (['발레', '무용', '연극', '영화', '사진', '건축', '예술'], '예체능/예술종합'),
    (['맞춤법', '띄어쓰기', '속담', '사자성어', '고사성어', '우리말', '어휘', '국어',
      '받아쓰기', '낱말'], '학습/국어'),
    (['글쓰기', '작문', '독후감', '토론', '발표'], '학습/글쓰기·말하기'),
    (['진로', '공부법', '습관', '자기계발', '리더십'], '학습/진로·자기계발'),
    (['성교육', '사춘기', '생리'], '학습/성교육'),
    (['건강', '안전', '응급', '병원', '치과', '영양', '식습관', '수면'], '학습/건강·안전'),
    (['도서관', '출판', '독서', '서점'], '학습/책읽기·책만들기'),
    (['한자', '천자문'], '학습/한자'),
    (['상식', '퀴즈', '사전'], '학습/상식'),
    (['동시', '시집', '시인'], '문학/시·동요·글모음'),
]

EN_RULES = [
    (r'\b(apples?|owls?|penguins?|gorillas?|monkeys?|dinosaurs?|dinos|snakes?|sloths?|bears?|cats?|dogs?|animals?|bugs?|insects?|butterfl(?:y|ies)|frogs?|whales?|sharks?|birds?|bees?|honeybees?|worms?|spiders?|mice|moles?|horses?|chickens?|ducks?)\b', '과학/생물'),
    (r'\b(rain\s*forest|seaside|seashore|ocean|volcano|planet|planets|moon|sun|stars?|space|weather|earth|seasons?)\b', '과학/지학'),
    (r'\b(alphabet|abc|counting|opposites|colou?rs?|shapes?|numbers?|first\s*words|dictionary)\b', '그림책/학습·인지'),
    (r'\b(math|maths|adding|subtract\w*|patterns?|sorting)\b', '수학/수학동화·소설'),
    (r'\b(art|artist|paint\w*|draw\w*|museum)\b', '예체능/미술'),
    (r'\b(music|song|songs|sing\w*|piano|orchestra)\b', '예체능/음악'),
    (r'\b(sport|sports|soccer|baseball|basketball|swimming)\b', '예체능/스포츠'),
    (r'\b(history|war|wars|president|revolution|ancient|castle|knights?|egypt)\b', '사회/세계역사'),
    (r'\b(community|city|town|neighbou?rs?|map|maps)\b', '사회/사회종합'),
    (r'\b(fairy\s*tale|fairy\s*tales|folktale|folk\s*tale|myths?|legends?|grimm|andersen|three\s*little|three\s*bears|three\s*pigs|gingerbread|cinderella)\b', '그림책/외국옛이야기·명작'),
    (r'\b(poems?|poetry|rhymes?|nursery)\b', '그림책/시·동요'),
]


PICTURE_RULES = [
    (r'\b(alphabet|abc|counting|count\b|opposites|colou?rs?|shapes?|numbers?|first\s*words|dictionary|a\s*book\s*of\s*(opposites|colors|colours|numbers|words))\b', '그림책/학습·인지'),
    (r"\b(fairy\s*tales?|folktales?|folk\s*tales?|myths?|legends?|grimm|andersen|three\s*little|three\s*bears|three\s*pigs|gingerbread|cinderella|sleeping\s*beauty|ugly\s*duckling)\b", '그림책/외국옛이야기·명작'),
    (r'\b(poems?|poetry|rhymes?|nursery)\b', '그림책/시·동요'),
    (r'\b(art|artist|paint\w*|draw\w*|museum|colou?rs)\b', '그림책/예술'),
]

FOREIGN_PEOPLE = ['간디', '말랄라', '피카소', '다빈치', '테슬라', '퀴리', '에디슨', '뉴턴',
                  '아인슈타인', '다윈', '간디', '툰베리', '쿠사마', '링컨', '처칠', '갈릴레오',
                  '코페르니쿠스', '노벨', '베토벤', '모차르트', '반고흐', '세잔', '마티스']


def tokens(text):
    return [t for t in re.split(r'[^0-9A-Za-z가-힣]+', text or '') if t]


def ko_keyword_field(*texts):
    toks = []
    for t in texts:
        toks.extend(tokens(t))
    for kw in FOREIGN_PEOPLE:
        if any(t.startswith(kw) for t in toks):
            return '사회/세계위인·인물'
    for kws, f in KO_RULES:
        for kw in kws:
            for t in toks:
                if t.startswith(kw):
                    return f
    return None

# ---------------------------------------------------------------- 카테고리 기본값
def author_is_korean(a):
    a = (a or '').strip()
    if not a:
        return None
    if re.search(r'[A-Za-z]', a):
        return False
    if re.match(r'^(출판사\s*편집부|편집부|연구소|기획|글|그림|보리|세계로|동글|벼레|간장|보영|무돌|NHK.*)$', a):
        return True
    a2 = re.sub(r'\s*[A-Z]$', '', a).strip()
    parts = a2.split()
    if len(parts) >= 2:
        return False               # '구스타프 세더룬드' 같은 외국 이름
    return len(a2) <= 4            # 2~4음절 한 단어는 국내 저자로 본다


def default_field(b):
    cat = b.get('category') or ''
    lv = b.get('level') or ''
    eng = is_english(b)
    ko = author_is_korean(b.get('author'))
    if eng:
        if cat == '지식책 베스트':
            return '과학/과학종합'
        if cat == '챕터북 베스트':
            return '챕터북/모험·판타지'
        if cat == '소설 베스트':
            return '문학/외국창작'
        if cat in ('중등 베스트', '중3이상 베스트'):
            return '문학/외국창작'
        if lv in ('J4', 'J5', 'J6', 'J7', 'J8') and cat in ('영책베스트 J1-J5', '우리집책장 영어책'):
            return '챕터북/모험·판타지'
        return '그림책/외국창작'
    # 한글책
    if cat in ('중등 베스트', '중3이상 베스트'):
        return '문학/국내창작' if ko else '문학/외국창작'
    if cat in ('베스트 5학년', '베스트 6학년'):
        return '문학/국내창작' if ko else '문학/외국창작'
    if cat == '베스트 4학년' and lv == 'JK6':
        return '문학/국내창작' if ko else '문학/외국창작'
    if ko is False:
        return '그림책/외국창작'
    return '그림책/국내창작'


# 챕터북·소설·지식책 목록에서 쓰는 주제 키워드 (그림책 키워드는 쓰지 않는다)
EN_KNOWLEDGE_RULES = [
    (r'\bwho\s*was\b|\bwho\s*is\b|\bwhere\s*is\b|\bwhat\s*was\b', '사회/세계위인·인물'),
    (r'\bhistory\b|\bhistorical\b|\bworld\s*war\b|\brevolution\b|\bancient\b|\bpresident\b|king\s*arthur|robin\s*hood', '사회/세계역사'),
    (r'\bscience\b|\bscientists?\b|\bspace\b|\bplanets?\b|\buniverse\b|\bocean\b|\banimals?\b|\bhuman\s*body\b|\bbrain\b|\bdinosaurs?\b|\bevolution\b|\bclimate\b|\bweather\b|\bphysics\b|\bchemistry\b|\bmaths?\b', '과학/과학종합'),
    (r'\barts?\b|\bartist\b|\bpainting\b|\bmuseum\b', '예체능/미술'),
    (r'\bmusic\b|\bcomposer\b|\borchestra\b', '예체능/음악'),
    (r'\bphilosoph\w*|\breligio\w*|\bsociety\b|\beconomy\b|\bpolitic\w*|\bgovernment\b', '사회/인문·철학'),
]

CHAPTERISH = {'챕터북 베스트', '소설 베스트', '지식책 베스트', '중등 베스트', '중3이상 베스트'}


def classify_field(b):
    cat = b.get('category') or ''
    title = b.get('title') or ''
    ko_title = b.get('koTitle') or ''
    series = b.get('series') or ''
    blob = ' '.join([title, ko_title, series]).lower()
    for pat, f in SERIES_RULES:
        if re.search(pat, blob):
            return f, 'series'
    if is_english(b):
        if cat == '지식책 베스트':
            # 지식책 목록만 주제 키워드를 본다. 챕터북·소설은 이야기책이라 시리즈·기본값으로 둔다.
            for pat, f in EN_KNOWLEDGE_RULES:
                if re.search(pat, blob):
                    return f, 'keyword'
            return default_field(b), 'category'
        if cat in CHAPTERISH:
            return default_field(b), 'category'
        for pat, f in PICTURE_RULES:
            if re.search(pat, blob):
                return f, 'keyword'
        return default_field(b), 'category'
    f = ko_keyword_field(title, ko_title)
    if f:
        return f, 'keyword'
    return default_field(b), 'category'


# ---------------------------------------------------------------- kind (영어책 종류)
READER_SERIES = (
    r'oxford\s*reading\s*tree|\[ort\]|songbirds|first\s*little\s*readers|sight\s*word|'
    r'i\s*can\s*read|ready\s*to\s*read|step\s*into\s*reading|usborne\s*(very\s*)?first\s*reading|'
    r'scholastic\s*reader|project\s*x|learn\s*to\s*read|buddy\s*readers|world\s*of\s*reading|'
    r'passport\s*to\s*reading|dk\s*readers|all\s*aboard|penguin\s*(young\s*)?readers|'
    r'reading\s*adventures|bright\s*and\s*early|beginner\s*books|early\s*reader|'
    r'banana\s*시리즈|i\s*am\s*reading|live\s*and\s*learn|read\s*with\s*dick\s*and\s*jane'
)
CHAPTER_SERIES = (
    r'magic\s*tree\s*house|nate\s*the\s*great|my\s*weird\s*school|captain\s*underpants|'
    r'horrid\s*henry|judy\s*moody|stink|owl\s*diaries|branches|geronimo|thea\s*stilton|'
    r'rainbow\s*magic|magic\s*kitten|magic\s*ballet|charmseekers|secret\s*mermaid|'
    r'treehouse|time\s*chronicles|ivy\s*\+\s*bean|mercy\s*watson|junie\s*b\.|cam\s*jansen|'
    r'zack\s*files|encyclopedia\s*brown|boxcar|a\s*to\s*z\s*mysteries|magic\s*school\s*bus.*chapter|'
    r'spongebob.*chapter|amelia\s*bedelia|clockwork|dragon\s*masters|press\s*start|'
    r'eerie\s*elementary|princess\s*in\s*black|bad\s*kitty|dory|roscoe|ready,?\s*freddy|'
    r'poppleton|bunjitsu|flat\s*stanley|katie\s*woo|narwhal|dragon\s*tales|horrible\s*harry|'
    r'black\s*lagoon|jigsaw\s*jones|critter\s*club|my\s*pet\s*slime|magic\s*bone|'
    r'heidi\s*heckelbeck|isadora\s*moon|upside-down|tom\s*gates|timmy\s*failure|'
    r'goddess\s*girls|jack\s*stalwart|shakespeare\s*story|daisy\s*and\s*the\s*trouble|'
    r'araminta|ghosthunters|magical\s*children|fairy\s*dust|cat\s*and\s*the\s*king|'
    r'greatest\s*adventures|whatever\s*after|tales\s*from\s*deckawoo|cobble\s*street|'
    r'monster\s*manor|claude|killer\s*cat|little\s*house|secret\s*school'
)
KNOWLEDGE_SERIES = (
    r'magic\s*school\s*bus|national\s*geographic|scholastic\s*science|mathstart|'
    r'let\'s\s*read\s*and\s*find\s*out|i\s*wonder\s*why|horrible\s*|murderous\s*maths|'
    r'who\s*was|where\s*is|what\s*was|who\s*would\s*win|fly\s*guy\s*presents|'
    r'oxford\s*read\s*and\s*discover|science\s*reader|brain\s*bank|time\s*to\s*discover|'
    r'wayland|primary\s*source|smart\s*about|getting\s*to\s*know|story\s*of\s*the\s*world|'
    r'national\s*geographic|dino\s*life|what\s*if\s*a|see\s*inside|scholastic\s*세계문화|'
    r'horrible\s*history|explosion\s*zone|danger\s*zone|dead\s*famous|famous\s*lives'
)
PICTURE_SERIES = (
    r'pigeon|elephant\s*and\s*piggie|berenstain|winnie\s*the\s*witch|curious\s*george|'
    r'peppa\s*pig|maisy|clifford|arthur|little\s*critter|froggy|meg\s*and\s*mog|'
    r'max\s*and\s*ruby|angelina|olivia|octonauts|paddington|mr\.?\s*men|little\s*miss|'
    r'princess\s*poppy|fairytale\s*hairdresser|my\s*first\s*little\s*house|'
    r'five\s*little\s*monkeys|eric\s*carle|dr\.?\s*seuss|supertato|bluey|fancy\s*nancy|'
    r'tacky|penny|katie\s*and|the\s*smartest\s*giant|knuffle\s*bunny|pete\s*the\s*cat'
)


def classify_kind(b):
    cat = b.get('category') or ''
    if cat in KIND_OF_CAT:
        return KIND_OF_CAT[cat]
    if not (is_english(b) or cat in EN_CATS):
        return None
    blob = ' '.join([(b.get('title') or ''), (b.get('series') or ''), (b.get('koTitle') or '')]).lower()
    if re.search(KNOWLEDGE_SERIES, blob):
        return '지식책'
    if re.search(CHAPTER_SERIES, blob):
        return '챕터북'
    if re.search(PICTURE_SERIES, blob):
        return '그림책'
    if re.search(READER_SERIES, blob):
        return '리더스'
    f = b.get('field') or ''
    if f.startswith('챕터북'):
        return '챕터북'
    if f.startswith('문학/'):
        return '소설'
    if f and not f.startswith('그림책/'):
        return '지식책'
    lv = b.get('level') or ''
    if lv in ('J4', 'J5', 'J6', 'J7', 'J8', 'J9', 'J10'):
        return '챕터북'
    return '그림책'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true')
    args = ap.parse_args()

    data = json.load(open(BOOKS_JSON, encoding='utf-8'))
    books = data['books']
    overrides = {}
    if os.path.exists(OVERRIDES):
        overrides = json.load(open(OVERRIDES, encoding='utf-8'))

    # 1) 기존 분야 정리(저작권 문구가 붙은 값) + 같은 책 색인
    cleaned = 0
    for b in books:
        f = b.get('field') or ''
        cf = clean_field(f)
        if cf != f:
            b['field'] = cf
            cleaned += 1

    filled = [b for b in books if (b.get('field') or '').strip()]
    by_key = {}
    by_title = collections.defaultdict(list)
    for b in filled:
        by_key[(norm(b['title']), norm(b.get('author')))] = b
        by_title[norm(b['title'])].append(b)

    blanks = [b for b in books if not (b.get('field') or '').strip()]
    stats = collections.Counter()
    srcs = {}
    for b in blanks:
        f = None
        src = None
        t = b['title']
        if t in overrides:
            f, src = overrides[t], 'override'
        if not f:
            hit = by_key.get((norm(t), norm(b.get('author'))))
            if hit:
                f, src = hit['field'], 'duplicate'
        if not f:
            hit = by_title.get(norm(t))
            if hit and len(hit) == 1 and hit[0]['field'].startswith('그림책/') and \
                    (b.get('level') or '') in ('JK2', 'JK3', 'JK4'):
                f, src = hit[0]['field'], 'duplicate-title'
        if not f:
            f, src = classify_field(b)
        if f not in ALLOWED:
            print('!! 허용되지 않은 분야', f, '|', t)
            f = default_field(b)
            src = 'fallback'
        b['field'] = f
        srcs[b['id']] = src
        stats[src] += 1

    # kind (영어책 종류)
    kinds = collections.Counter()
    for b in books:
        if 'kind' in b and b['kind']:
            kinds[b['kind']] += 1
            continue
        k = classify_kind(b)
        if k:
            b['kind'] = k
            kinds[k] += 1

    remaining = [b for b in books if not (b.get('field') or '').strip()]
    print(f'빈 분야 남음: {len(remaining)} / 정리한 기존 분야 값: {cleaned}')
    print('분류 근거:', dict(stats))
    print('kind 분포:', dict(kinds))

    # 리포트
    report = {
        'filled': len(blanks),
        'sources': dict(stats),
        'kinds': dict(kinds),
        'byField': dict(collections.Counter(b['field'] for b in blanks).most_common()),
        'byCategoryField': {
            c: dict(collections.Counter(b['field'] for b in blanks if b['category'] == c).most_common())
            for c in sorted({b['category'] for b in blanks})
        },
        'defaulted': [
            {'id': b['id'], 'cat': b['category'], 'lv': b.get('level'), 'title': b['title'],
             'author': b.get('author'), 'field': b['field']}
            for b in blanks if srcs.get(b['id']) == 'category'
        ],
    }
    json.dump(report, open(REPORT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('리포트:', REPORT)

    if args.dry_run:
        return
    data['count'] = len(books)
    json.dump(data, open(BOOKS_JSON, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    with open(BOOKS_JS, 'w', encoding='utf-8') as fh:
        fh.write('window.__BOOKS = ' + json.dumps(data, ensure_ascii=False, separators=(',', ':')) + ';\n')
    print('books.json / books.js 갱신 완료')


if __name__ == '__main__':
    main()
