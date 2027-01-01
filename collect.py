# -*- coding: utf-8 -*-
"""매일 저녁 실행: 매크로 지표(macro.json) + 투자자별 수급(data.json, days/*.json)"""
import csv, io, json, os, time
import datetime as dt
from pykrx import stock

# ---------------- 설정 ----------------
INVESTORS = ["연기금", "사모", "투신", "기관합계", "외국인", "개인"]   # data.json 의 v 순서
GROUPS = {
    "pension": ["연기금"],
    "foreign": ["외국인"],
    "inst3":   ["연기금", "사모", "투신"],
    "inst3f":  ["연기금", "사모", "투신", "외국인"],
}
TRACK = ["연기금", "사모", "투신", "외국인"]   # 연속 일수 계산에 필요한 투자자
MARKETS = ["KOSPI", "KOSDAQ"]
HIST_DAYS = 125    # 거래일 목록 길이 (연속 일수 처음 계산, 이동평균 120일에 사용)
MA_DAYS = 120      # 정배열·역배열 판단에 쓰는 기간(거래일) — 5·10·20·60·120일선
DETAIL_DAYS = 20   # 종목 상세(표·차트)에 보여줄 기간(거래일)
MIN_AMT = 10.0     # 순위에 올릴 최소 금액(억 원)
TOP_N = 15
SLEEP = 0.7

MACRO = [  # (키, 이름, 야후 티커, 구분)
    ("dow",    "다우",              "^DJI",    "지수"),
    ("nasdaq", "나스닥",            "^IXIC",   "지수"),
    ("sp500",  "S&P 500",           "^GSPC",   "지수"),
    ("sox",    "필라델피아 반도체",  "^SOX",    "지수"),
    ("kospi",  "코스피",            "^KS11",   "지수"),
    ("kosdaq", "코스닥",            "^KQ11",   "지수"),
    ("us10y",  "미국 10년물 금리",   "^TNX",    "매크로"),
    ("wti",    "WTI 유가",          "CL=F",    "매크로"),
    ("gold",   "금",                "GC=F",    "매크로"),
    ("btc",    "비트코인",          "BTC-USD", "매크로"),
]
MACRO_DAYS = 200   # 달력 기준 보관 기간

# 국내 업종(섹터) 구성 — 대표 종목을 직접 정해 둠 (빠진 종목·코드 오류는 자동으로 건너뜀)
SECTORS = [
    ("반도체", ["005930", "000660", "042700", "403870", "058470", "039030", "240810", "000990", "095340", "357780",
               "399720", "200710", "094360", "432720"]),   # AI 칩 설계: 가온칩스·에이디테크놀로지·칩스앤미디어·퀄리타스반도체
    ("전력/에너지", ["034020", "267260", "010120", "298040", "103590", "000500", "015760", "006260", "001440", "052690"]),
    ("바이오", ["207940", "068270", "196170", "000100", "128940", "326030", "141080", "028300", "145020", "302440"]),
    ("IT/플랫폼", ["035420", "035720", "018260", "259960", "036570", "251270", "323410", "377300", "181710", "293490"]),
    ("지주사", ["402340", "034730", "003550", "000880", "078930", "004800", "001040", "267250"]),
    ("2차전지", ["373220", "006400", "051910", "247540", "086520", "003670", "066970", "096770", "005070", "278280"]),
    ("소비재", ["066570", "003230", "090430", "051900", "097950", "271560", "033780", "004370", "192820", "161890"]),
    ("인프라/건설", ["028260", "000720", "006360", "047040", "375500", "028050", "294870", "002380"]),
    ("기계", ["000150", "241560", "267270", "454910", "112610"]),
    ("로봇", ["277810", "454910", "232680", "108490", "058610", "117730",
             "030530", "000150", "437730", "090710", "056080", "090360", "388720", "160190", "079370", "060720"]),   # 060720 KH바텍
    ("데이터센터", ["001440", "000500", "006260", "053080", "119850", "298040", "267260", "178320", "007660"]),
    ("광통신", ["010170", "046970", "138080", "050890", "230240", "069540", "056360"]),
    ("원자력", ["034020", "052690", "051600", "032820", "083650", "105840", "006910", "094820"]),
    ("금융", ["105560", "055550", "086790", "316140", "138040", "032830", "000810", "024110", "071050", "006800"]),
    ("자동차", ["005380", "000270", "012330", "086280", "011210", "204320", "018880"]),
    ("조선/해운", ["329180", "009540", "042660", "010140", "011200", "010620", "017960", "028670"]),
    ("화학/소재", ["005490", "011170", "010130", "004020", "011780", "009830", "010060"]),
    ("방산", ["012450", "079550", "047810", "064350", "272210", "103140"]),
    ("K-컬처", ["352820", "035900", "041510", "122870", "035760", "253450", "376300", "278470"]),
]
# 주도섹터 탭: 테마별 대표 종목 (종목별 등락률을 같은 비중으로 평균해 섹터 지수를 만듦)
LEAD_SECTORS = [
    ("반도체 대형주", ["005930", "000660"]),   # 삼성전자 SK하이닉스
    ("반도체 소부장", ["042700", "403870", "058470", "039030", "240810", "036930", "031980", "095340", "089030", "357780", "005290", "067310", "064760", "084370", "074600", "140860", "098460", "039440", "079370", "232140", "003160", "102120", "399720", "200710", "322310", "348210", "036810", "281820", "131970", "033640", "101490", "417500", "319660", "101160", "183300", "059090", "405100", "064290"]),   # 한미반도체 HPSP 리노공업 이오테크닉스 원익IPS 주성엔지니어링 피에스케이홀딩스 ISC 테크윙 솔브레인 동진쎄미켐 하나마이크론 티씨케이 유진테크 원익QnC 파크시스템스 고영 에스티아이 제우스 와이씨 디아이 어보브반도체 가온칩스 에이디테크놀로지 오로스테크놀로지 넥스틴 에프에스티 케이씨텍 두산테스나 네패스 에스앤에스텍 제이아이테크 피에스케이 월덱스 코미코 미코 큐알티 인텍플러스
    ("기판·네트워크", ["007660", "353200", "222800", "007810", "009150", "011070", "050890", "032500", "090460", "195870", "356860", "251370", "049080", "218410", "138080", "230240", "178320", "089010", "161580", "204270"]),   # 이수페타시스 대덕전자 심텍 코리아써키트 삼성전기 LG이노텍 쏠리드 케이엠더블유 비에이치 해성디에스 티엘비 와이엠티 기가레인 RFHIC 오이솔루션 에치에프알 서진시스템 켐트로닉스 필옵틱스 제이앤티씨
    ("2차전지", ["373220", "006400", "247540", "086520", "003670", "066970", "005070", "361610", "078600", "047050", "011790", "450080", "336370", "278280", "121600", "393890", "137400", "372170", "457190", "093370", "005420", "417200"]),   # LG에너지솔루션 삼성SDI 에코프로비엠 에코프로 포스코퓨처엠 엘앤에프 코스모신소재 SK아이이테크놀로지 대주전자재료 포스코인터내셔널 SKC 에코프로머티 솔루스첨단소재 천보 나노신소재 더블유씨피 피엔티 윤성에프앤씨 이수스페셜티케미컬 후성 코스모화학 LS머트리얼즈
    ("바이오", ["207940", "068270", "196170", "000100", "128940", "326030", "141080", "028300", "000250", "298380", "068760", "302440", "310210", "087010", "475830", "347850", "195940", "006280", "185750", "069620", "009420", "226950", "358570", "397030", "476060", "950160", "140410", "214450"]),   # 삼성바이오로직스 셀트리온 알테오젠 유한양행 한미약품 SK바이오팜 리가켐바이오 HLB 삼천당제약 에이비엘바이오 셀트리온제약 SK바이오사이언스 보로노이 펩트론 오름테라퓨틱 디앤디파마텍 HK이노엔 녹십자 종근당 대웅제약 한올바이오파마 올릭스 지아이이노베이션 에이프릴바이오 온코닉테라퓨틱스 코오롱티슈진 메지온 파마리서치
    ("의료AI", ["328130", "338220", "315640", "322510", "384470", "108860", "226330", "290090", "458870"]),   # 루닛 뷰노 딥노이드 제이엘케이 코어라인소프트 셀바스AI 신테카바이오 트윔 씨어스
    ("의료기기", ["214150", "336570", "145720", "039840", "043150", "041830", "228670", "039200", "214450", "145020", "149980", "096530", "137310", "099190", "228850", "100120", "086900", "003090", "290650", "200670"]),   # 클래시스 원텍 덴티움 디오 바텍 인바디 레이 오스코텍 파마리서치 휴젤 하이로닉 씨젠 에스디바이오센서 아이센스 레이언스 뷰웍스 메디톡스 대웅 엘앤씨바이오 휴메딕스
    ("자동차", ["005380", "000270", "012330", "204320", "011210", "018880", "005850", "010690", "200880", "005387", "161390", "073240", "002350", "060980", "015750", "064960", "170030", "007340", "215360", "123410", "126640"]),   # 현대차 기아 현대모비스 HL만도 현대위아 한온시스템 에스엘 화신 서연이화 현대차2우B 한국타이어앤테크놀로지 금호타이어 넥센타이어 HL홀딩스 성우하이텍 SNT모티브 현대공업 DN오토모티브 우리산업 코리아에프티 화신정공
    ("조선·중공업", ["329180", "042660", "010140", "009540", "082740", "443060", "075580", "071970", "097230", "017960", "033500", "077970", "064820", "101930", "0008Z0", "014620", "023160", "013030", "054540", "460930", "086670", "096350", "333430", "014940", "099410", "100090", "085310"]),   # HD현대중공업 한화오션 삼성중공업 HD한국조선해양 한화엔진 HD현대마린솔루션 세진중공업 HD현대마린엔진 HJ중공업 한국카본 동성화인텍 STX엔진 케이프 인화정공 에스엔시스 성광벤드 태광 하이록코리아 삼영엠텍 현대힘스 비엠티 대창솔루션 일승 오리엔탈정공 동방선기 SK오션플랜트 엔케이
    ("방산", ["012450", "064350", "079550", "103140", "272210", "065450", "003570", "010820", "047810", "011210", "077970", "064960", "005870", "013810", "214430", "024740", "448710", "484590", "484870", "119500", "361390", "368770"]),   # 한화에어로스페이스 현대로템 LIG디펜스앤에어로스페이스 풍산 한화시스템 빅텍 SNT다이내믹스 퍼스텍 한국항공우주 현대위아 STX엔진 SNT모티브 휴니드 스페코 아이쓰리시스템 한일단조 코츠테크놀로지 삼양컴텍 엠앤씨솔루션 포메탈 제노코 파이버프로
    ("우주항공", ["047810", "099320", "189300", "211270", "451760", "274090", "361390", "462350", "478340", "012450", "272210", "474170", "347700", "295310", "488900", "045100", "100790"]),   # 한국항공우주 쎄트렉아이 인텔리안테크 AP위성 컨텍 켄코아에어로스페이스 제노코 이노스페이스 나라스페이스테크놀로지 한화에어로스페이스 한화시스템 루미르 스피어 에이치브이엠 비츠로넥스텍 한양이엔지 미래에셋벤처투자
    ("전력기기", ["267260", "010120", "298040", "103590", "033100", "006260", "000500", "001440", "062040", "229640", "006340", "189860", "007610", "042370", "082920", "199820", "024840", "388050", "267250", "015860", "060370", "264660", "027040"]),   # HD현대일렉트릭 LS ELECTRIC 효성중공업 일진전기 제룡전기 LS 가온전선 대한전선 산일전기 LS에코에너지 대원전선 서전기전 선도전기 비츠로테크 비츠로셀 제일일렉트릭 KBI메탈 지투파워 HD현대 일진홀딩스 LS마린솔루션 씨앤지하이테크 서울전자통신
    ("원자력", ["034020", "052690", "051600", "032820", "083650", "105840", "006910", "015760", "000150", "094820", "019990", "011700", "086670", "046120", "126720", "014620", "457550", "100840", "000720", "028260", "047040", "007460", "053050", "036190", "079980"]),   # 두산에너빌리티 한전기술 한전KPS 우리기술 비에이치아이 우진 보성파워텍 한국전력 두산 일진파워 에너토크 한신기계 비엠티 오르비텍 수산인더스트리 성광벤드 우진엔텍 SNT에너지 현대건설 삼성물산 대우건설 에이프로젠 지에스이 금화피에스시 휴비스
    ("태양광·신재생", ["009830", "010060", "322000", "112610", "100090", "018000", "389260", "297090", "095910", "011930", "456040", "000880", "475150", "100130", "060370", "336260", "382900", "018670", "126340", "089980"]),   # 한화솔루션 OCI홀딩스 HD현대에너지솔루션 씨에스윈드 SK오션플랜트 유니슨 대명에너지 씨에스베어링 에스에너지 신성이엔지 OCI 한화 SK이터닉스 동국S&C LS마린솔루션 두산퓨얼셀 범한퓨얼셀 SK가스 비나텍 상아프론테크
    ("화학·정유", ["051910", "011170", "011780", "096770", "010950", "298050", "006650", "014680", "011790", "051915", "298020", "120110", "009830", "002380", "004000", "178920", "285130", "161000", "003240", "005950", "456040", "004430", "014830", "018670", "078930", "014530", "004090"]),   # LG화학 롯데케미칼 금호석유화학 SK이노베이션 S-Oil HS효성첨단소재 대한유화 한솔케미칼 SKC LG화학우 효성티앤씨 코오롱인더 한화솔루션 KCC 롯데정밀화학 PI첨단소재 SK케미칼 애경케미칼 태광산업 이수화학 OCI 송원산업 유니드 SK가스 GS 극동유화 한국석유
    ("철강·비철금속", ["005490", "004020", "010130", "460860", "001430", "000670", "460850", "306200", "103140", "009520", "002710", "071090", "005010", "092790", "002220", "016380", "008420", "012800", "021050", "001780", "018470", "006110", "032560", "058430", "000970"]),   # POSCO홀딩스 현대제철 고려아연 동국제강 세아베스틸지주 영풍 동국씨엠 세아제강 풍산 포스코엠텍 TCC스틸 하이스틸 휴스틸 넥스틸 한일철강 KG스틸 문배철강 대창 서원 알루코 조일알미늄 삼아알미늄 황금에스티 포스코스틸리온 한국주철관
    ("건설", ["000720", "375500", "006360", "047040", "294870", "028050", "013580", "012630", "009410", "002990", "003070", "014790", "005960", "035890", "004960", "021320", "023960", "037440", "002150", "053690", "210980"]),   # 현대건설 DL이앤씨 GS건설 대우건설 IPARK현대산업개발 삼성E&A 계룡건설 HDC 태영건설 금호건설 코오롱글로벌 HL D&I 동부건설 서희건설 한신공영 KCC건설 에쓰씨엔지니어링 희림 도화엔지니어링 한미글로벌 SK디앤디
    ("운송·물류", ["011200", "003490", "000120", "028670", "086280", "180640", "005880", "002320", "298690", "003280", "044450", "465770", "004140", "004360", "009180", "001040", "009070", "124560"]),   # HMM 대한항공 CJ대한통운 팬오션 현대글로비스 한진칼 대한해운 한진 에어부산 흥아해운 KSS해운 STX그린로지스 동방 세방 한솔로지스틱스 CJ KCTC 태웅로직스
    ("은행", ["105560", "055550", "086790", "316140", "024110", "138930", "175330", "139130", "323410", "006220"]),   # KB금융 신한지주 하나금융지주 우리금융지주 기업은행 BNK금융지주 JB금융지주 iM금융지주 카카오뱅크 제주은행
    ("증권", ["006800", "071050", "005940", "016360", "039490", "003540", "003530", "030210", "001200", "078020", "001510", "001270", "003470", "001500", "030610", "001290", "016610", "001750", "001720"]),   # 미래에셋증권 한국금융지주 NH투자증권 삼성증권 키움증권 대신증권 한화투자증권 다올투자증권 유진투자증권 LS증권 SK증권 부국증권 유안타증권 현대차증권 교보증권 상상인증권 DB증권 한양증권 신영증권
    ("보험", ["032830", "000810", "005830", "001450", "088350", "138040", "000370", "085620", "003690", "000540", "000400"]),   # 삼성생명 삼성화재 DB손해보험 현대해상 한화생명 메리츠금융지주 한화손해보험 미래에셋생명 코리안리 흥국화재 롯데손해보험
    ("소프트웨어·IT서비스", ["035420", "035720", "018260", "022100", "307950", "030520", "377300", "286940", "181710", "042000", "079940", "093320", "034730", "035510", "010280", "045510", "058970", "060250", "023590", "053580", "294570", "163730", "234340", "035600", "262840", "064480", "394280"]),   # NAVER 카카오 삼성에스디에스 포스코DX 현대오토에버 한컴 카카오페이 롯데이노베이트 NHN 카페24 가비아 케이아이엔엑스 SK 신세계 I&C 아이티센엔텍 정원엔시스 엠로 NHN KCP 다우기술 웹케시 쿠콘 핑거 헥토파이낸셜 KG이니시스 아이퀘스트 브리지텍 오픈엣지테크놀로지
    ("게임", ["259960", "036570", "251270", "263750", "293490", "462870", "112040", "194480", "181710", "078340", "063080", "095660", "192080", "069080", "067000", "052790", "023770", "101730", "225570", "047080"]),   # 크래프톤 NC 넷마블 펄어비스 카카오게임즈 시프트업 위메이드 데브시스터즈 NHN 컴투스 컴투스홀딩스 네오위즈 더블유게임즈 웹젠 조이시티 액토즈소프트 플레이위드 위메이드맥스 넥슨게임즈 한빛소프트
    ("미디어·콘텐츠", ["253450", "035760", "030000", "067160", "036420", "241840", "086980", "079160", "160550", "206560", "054780", "046390", "068050", "047820", "034120", "053210", "048910", "263720", "020120"]),   # 스튜디오드래곤 CJ ENM 제일기획 SOOP 콘텐트리중앙 에이스토리 쇼박스 CJ CGV NEW 덱스터 키이스트 삼화네트웍스 팬엔터테인먼트 초록뱀미디어 SBS 스카이라이프 대원미디어 디앤씨미디어 키다리스튜디오
    ("K팝·엔터", ["352820", "035900", "041510", "122870", "376300", "182360", "032800", "048550", "054780", "473980", "037270"]),   # 하이브 JYP Ent. 에스엠 와이지엔터테인먼트 디어유 큐브엔터 판타지오 SM C&C 키이스트 노머스 YG PLUS
    ("화장품", ["090430", "051900", "192820", "161890", "257720", "278470", "018290", "241710", "114840", "018250", "950140", "352480", "214420", "237880", "439090", "003350", "159580", "078520", "483650", "214450", "251970", "024720", "086710", "377740"]),   # 아모레퍼시픽 LG생활건강 코스맥스 한국콜마 실리콘투 에이피알 브이티 코스메카코리아 아이패밀리에스씨 애경산업 잉글우드랩 씨앤씨인터내셔널 토니모리 클리오 마녀공장 한국화장품제조 제로투세븐 에이블씨엔씨 달바글로벌 파마리서치 펌텍코리아 콜마홀딩스 선진뷰티사이언스 바이오노트
    ("음식료", ["003230", "097950", "271560", "004370", "005300", "005180", "000080", "017810", "007310", "001680", "280360", "267980", "051500", "136480", "027740", "006040", "003960", "005740", "101530", "003920", "072710", "103840", "357230"]),   # 삼양식품 CJ제일제당 오리온 농심 롯데칠성 빙그레 하이트진로 풀무원 오뚜기 대상 롯데웰푸드 매일유업 CJ프레시웨이 하림 마니커 동원산업 사조대림 크라운해태홀딩스 해태제과식품 남양유업 농심홀딩스 우양 에이치피오
    ("소비·여행", ["008770", "039130", "034230", "035250", "080160", "032350", "272450", "089590", "114090", "023530", "004170", "069960", "139480", "282330", "007070", "383220", "020000", "093050", "111770", "105630", "298690", "094850", "104620", "038390", "021240", "071840"]),   # 호텔신라 하나투어 파라다이스 강원랜드 모두투어 롯데관광개발 진에어 제주항공 GKL 롯데쇼핑 신세계 현대백화점 이마트 BGF리테일 GS리테일 F&F 한섬 LF 영원무역 한세실업 에어부산 참좋은여행 노랑풍선 레드캡투어 코웨이 롯데하이마트
    ("배당·지주", ["034730", "003550", "267250", "078930", "000880", "001040", "000150", "028260", "006260", "402340", "383800", "000240", "004800", "002020", "000210", "180640", "072710", "002790", "029780", "033780", "017670", "030200", "032640", "088980"]),   # SK LG HD현대 GS 한화 CJ 두산 삼성물산 LS SK스퀘어 LX홀딩스 한국앤컴퍼니 효성 코오롱 DL 한진칼 농심홀딩스 아모레퍼시픽홀딩스 삼성카드 KT&G SK텔레콤 KT LG유플러스 맥쿼리인프라
    ("사이버보안", ["053800", "263860", "042510", "054920", "203650", "150900", "136540", "067920", "356680", "411080", "434480", "290270", "456010", "131090", "356890", "208350", "184230", "192250"]),   # 안랩 지니언스 라온시큐어 한컴위드 드림시큐리티 파수AI 윈스테크넷 이글루 엑스게이트 샌즈랩 모니터랩 휴네시온 아이씨티케이 시큐브 싸이버원 지란지교시큐리티 SGA솔루션즈 케이사인
    ("양자암호·인증", ["456010", "115500", "046970", "356680", "056360", "317120", "158430", "066310", "115440", "203650", "062970", "072990", "050890", "041460"]),   # 아이씨티케이 케이씨에스 우리로 엑스게이트 코위버 라닉스 아톤 큐에스아이 우리넷 드림시큐리티 한국첨단소재 에이치시티 쏠리드 한국전자인증
    ("AI 소프트웨어", ["304100", "402030", "377480", "041020", "108860", "047560", "300080", "030520", "301300", "347860", "300120", "065370", "205100", "307870", "488280", "189330", "096250", "417860"]),   # 솔트룩스 코난테크놀로지 마음AI 폴라리스오피스 셀바스AI 이스트소프트 플리토 한컴 바이브컴퍼니 알체라 라온피플 위세아이텍 엑셈 비투엔 에스투더블유 씨이랩 와이즈넛 오브젠
    ("유리기판", ["011790", "161580", "112290", "089010", "204270", "102710", "078150", "420770", "009150", "011070", "036930", "452190", "083500", "051980"]),   # SKC 필옵틱스 와이씨켐 켐트로닉스 제이앤티씨 이엔에프테크놀로지 HB테크놀러지 기가비스 삼성전기 LG이노텍 주성엔지니어링 한빛레이저 에프엔에스테크 중앙첨단소재
    ("수소", ["336260", "382900", "018670", "298040", "271940", "126340", "126880", "089980", "009830", "120110", "096770", "011320", "383310", "031330"]),   # 두산퓨얼셀 범한퓨얼셀 SK가스 효성중공업 일진하이솔루스 비나텍 제이엔케이글로벌 상아프론테크 한화솔루션 코오롱인더 SK이노베이션 유니크 에코프로에이치엔 에스에이엠티
    ("비만치료제", ["128940", "087010", "347850", "389470", "067080", "000100", "243070", "170900", "249420", "214260", "138610", "009290", "456160"]),   # 한미약품 펩트론 디앤디파마텍 인벤티지랩 대화제약 유한양행 휴온스 동아에스티 일동제약 라파스 나이벡 광동제약 지투지바이오
    ("핀테크·스테이블코인", ["377300", "060250", "064260", "234340", "035600", "094480", "041460", "158430", "294570", "053580", "181710", "279570", "323410", "053300", "201490", "112040", "041190", "003530"]),   # 카카오페이 NHN KCP 다날 헥토파이낸셜 KG이니시스 갤럭시아머니트리 한국전자인증 아톤 쿠콘 웹케시 NHN 케이뱅크 카카오뱅크 한국정보인증 미투온 위메이드 우리기술투자 한화투자증권
    ("데이터센터·냉각", ["018260", "093320", "100090", "010120", "267260", "298040", "083450", "058610", "032820", "066570", "001820", "119850", "032500"]),   # 삼성에스디에스 케이아이엔엑스 SK오션플랜트 LS ELECTRIC HD현대일렉트릭 효성중공업 GST 에스피지 우리기술 LG전자 삼화콘덴서 지엔씨에너지 케이엠더블유
    ("전선·구리", ["006260", "001440", "000500", "229640", "006340", "103590", "103140", "010130", "025820", "021050", "024840", "060370"]),   # LS 대한전선 가온전선 LS에코에너지 대원전선 일진전기 풍산 고려아연 이구산업 서원 KBI메탈 LS마린솔루션
    ("HBM·후공정", ["042700", "000660", "067310", "079370", "031980", "003160", "039030", "089030", "033640", "064290", "039440", "131970", "394280", "095340", "058470", "131290", "200470"]),   # 한미반도체 SK하이닉스 하나마이크론 제우스 피에스케이홀딩스 디아이 이오테크닉스 테크윙 네패스 인텍플러스 에스티아이 두산테스나 오픈엣지테크놀로지 ISC 리노공업 티에스이 에이팩트
    ("로봇", ["277810", "454910", "232680", "108490", "058610", "117730", "030530", "000150", "437730", "090710", "056080", "090360", "388720", "160190", "079370", "060720", "348340", "270660", "466100", "060280", "459510"]),   # 레인보우로보틱스 두산로보틱스 라온로보틱스 로보티즈 에스피지 티로보틱스 원익홀딩스 두산 삼현 휴림로봇 유진로봇 로보스타 유일로보틱스 하이젠알앤엠 제우스 KH바텍 뉴로메카 에브리봇 클로봇 큐렉소 나우로보틱스
]
LEAD_HOT = 10.0     # 섹터 지수가 20일 평균보다 이 % 이상 높으면 '과열'
LEAD_WEEKS = 12     # 주간 순위 변화 표에 보여줄 주 수
SYNC_CHG = 2.0      # 업종 평균 등락률이 이 % 이상이고
SYNC_UP = 0.6       # 구성 종목의 이 비율 이상이 올랐으면 '업종 동반 강세'

# 미국 히트맵: 업종별 주요 종목 (시가총액은 실행 때마다 받아옴)
HEAT = {
    "기술": ["AAPL", "MSFT", "NVDA", "AVGO", "ORCL", "AMD", "CRM", "ADBE", "CSCO", "QCOM", "TXN", "INTC",
             "MU", "AMAT", "LRCX", "KLAC", "IBM", "NOW", "PLTR", "ANET"],
    "커뮤니케이션": ["GOOGL", "META", "NFLX", "DIS", "TMUS", "VZ", "T"],
    "경기소비재": ["AMZN", "TSLA", "HD", "MCD", "LOW", "BKNG", "NKE", "SBUX"],
    "금융": ["BRK-B", "JPM", "V", "MA", "BAC", "WFC", "GS", "MS", "AXP", "C", "BLK", "SCHW"],
    "헬스케어": ["LLY", "UNH", "JNJ", "ABBV", "MRK", "TMO", "ABT", "ISRG", "AMGN", "PFE"],
    "산업재": ["GE", "CAT", "RTX", "HON", "UNP", "BA", "DE", "LMT", "UPS"],
    "필수소비재": ["WMT", "COST", "PG", "KO", "PEP", "PM"],
    "에너지": ["XOM", "CVX", "COP"],
    "유틸리티·부동산·소재": ["NEE", "SO", "PLD", "AMT", "LIN"],
}
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36",
      "Referer": "https://www.cnn.com/"}

DIR = os.path.dirname(os.path.abspath(__file__))
DAYS_DIR = os.path.join(DIR, "days")
PX_DIR = os.path.join(DIR, "px")
SIG_DIR = os.path.join(DIR, "signals")   # 저녁 확정 신호 기록 (성적표용)
SIG_KEEP = 60                           # 신호 기록 보관 기간(거래일)


def load(name, default):
    try:
        with open(os.path.join(DIR, name), encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def save(name, obj):
    path = os.path.join(DIR, name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))


def kst_now():
    return dt.datetime.utcnow() + dt.timedelta(hours=9)


def eok(won):
    return round(float(won) / 1e8, 1)


# ---------------- 매크로 ----------------
def get_retry(url, tries=3, timeout=60):
    import requests
    last = None
    for i in range(tries):
        try:
            r = requests.get(url, headers=UA, timeout=timeout)
            r.raise_for_status()
            return r
        except Exception as e:
            last = e
            time.sleep(5 * (i + 1))
    raise last


def fetch_market_flows():
    """코스피·코스닥 시장 전체 투자자별 순매수 (억 원): [날짜, 개인, 외국인, 기관]"""
    now = kst_now()
    start = (now - dt.timedelta(days=MACRO_DAYS)).strftime("%Y%m%d")
    out = {}
    for key, mk in (("kospi", "KOSPI"), ("kosdaq", "KOSDAQ")):
        df = stock.get_market_trading_value_by_date(start, now.strftime("%Y%m%d"), mk)
        time.sleep(SLEEP)
        fcol = "외국인합계" if "외국인합계" in df.columns else "외국인"
        out[key] = [[d.strftime("%Y-%m-%d"), eok(r["개인"]), eok(r[fcol]), eok(r["기관합계"])]
                    for d, r in df.iterrows()]
        print("시장 수급", key, out[key][-1] if out[key] else "없음")
    return out


def isin_check(body):
    """ISIN 마지막 검증숫자"""
    digits = "".join(str(int(c, 36)) for c in body)
    total = 0
    for i, ch in enumerate(reversed(digits)):
        d = int(ch) * (2 if i % 2 == 0 else 1)
        total += d // 10 + d % 10
    return str((10 - total % 10) % 10)


def fetch_futures_flows():
    """코스피200 선물 투자자별 순매수 (다음 금융): [날짜, 개인, 외국인, 기관]  ※ 시험 단계
    다음 금융의 선물 투자자 값은 월물별이 아니라 전 월물 합계라, 상장된 월물 하나만 조회하면 됨"""
    import requests
    now = kst_now()
    cands = []   # 아직 만기 전인 가까운 월물부터 시도
    for yy in (now.year, now.year + 1):
        for mnum, mm in ((3, "3"), (6, "6"), (9, "9"), (12, "C")):
            if yy == now.year and mnum < now.month:
                continue
            body = f"KR4A01{str(yy)[-1]}{mm}000"
            cands.append(body + isin_check(body))
    headers = {"User-Agent": UA["User-Agent"], "Referer": "https://finance.daum.net/domestic/futures"}
    for isin in cands:
        url = f"https://finance.daum.net/api/future/{isin}/days?page=1&perPage=100&pagination=true"
        try:
            r = requests.get(url, headers=headers, timeout=30)
            j = r.json()
        except Exception as e:
            print("선물 시험", isin, "실패", e)
            continue
        data = j.get("data") if isinstance(j, dict) else j
        if not data:
            print("선물 시험", isin, "자료 없음", str(j)[:200])
            continue
        print("선물 시험", isin, "항목:", sorted(data[0].keys()))
        print("선물 시험 첫 줄:", data[0])

        def pick(d, word):   # 계약 수(volume) 항목을 먼저, 없으면 다른 순매수 항목
            found = [k for k, v in d.items() if word in k.lower()
                     and ("straight" in k.lower() or "net" in k.lower()) and isinstance(v, (int, float))]
            found.sort(key=lambda k: 0 if "volume" in k.lower() else 1)
            return found[0] if found else None
        # 다음 금융 항목 이름: 개인 privateSettlement, 외국인 foreignSettlement, 기관 institutionSettlement (계약 수)
        known = {"individual": "privateSettlement", "foreign": "foreignSettlement", "institution": "institutionSettlement"}
        keys = {w: (known[w] if known[w] in data[0] else pick(data[0], w)) for w in known}
        print("선물 시험 쓰는 항목:", keys)
        if not all(keys.values()):
            raise RuntimeError("선물 항목 이름을 못 찾음")
        rows, px = [], []
        for d in data:
            ds = str(d.get("date") or d.get("tradeDate") or "")[:10]
            if len(ds) == 10:
                rows.append([ds, float(d[keys["individual"]] or 0), float(d[keys["foreign"]] or 0),
                             float(d[keys["institution"]] or 0)])
                if d.get("tradePrice") is not None:
                    px.append([ds, round(float(d["tradePrice"]), 2)])
        rows.sort()
        px.sort()
        print("선물 시험 결과", len(rows), "일", rows[-2:])
        if not rows or rows[-1][0] < (now - dt.timedelta(days=10)).strftime("%Y-%m-%d"):
            print("선물 시험", isin, "최근 자료가 아님, 다음 월물 시도")
            continue
        unit = "계약" if ("settlement" in keys["foreign"].lower() or "volume" in keys["foreign"].lower()) else "다음 금융 기준"
        top = max(data, key=lambda d: str(d.get("date", "")))
        return {"unit": unit, "rows": rows, "keys": keys, "px": px,
                "chg": top.get("changePrice"), "rate": top.get("changeRate"),
                "at": kst_now().strftime("%Y-%m-%d %H:%M")}
    raise RuntimeError("선물 자료를 못 받음")


EVE = [  # (구분, [(이름, 야후 티커)])
    ("미국 선물", [("나스닥100 선물", "NQ=F"), ("S&P500 선물", "ES=F"), ("다우 선물", "YM=F")]),
    ("반도체·빅테크 프리장", [("SK하이닉스 ADR", "SKHY"), ("엔비디아", "NVDA"), ("AMD", "AMD"), ("마이크론", "MU"), ("브로드컴", "AVGO"),
                         ("TSMC", "TSM"), ("반도체 ETF", "SOXX"), ("애플", "AAPL"), ("마이크로소프트", "MSFT")]),
    ("유럽 증시", [("독일 DAX", "^GDAXI"), ("유로스톡스50", "^STOXX50E"), ("영국 FTSE", "^FTSE")]),
    ("유가·금리·환율", [("WTI 유가", "CL=F"), ("미국 10년물", "^TNX"), ("달러/원", "KRW=X")]),
]


def fetch_evening():
    """저녁 8시 전 체크: 미국 선물, 프리장 반도체·빅테크, 유럽 증시, 유가·금리·환율"""
    import yfinance as yf
    groups = []
    for gname, lst in EVE:
        items = []
        for name, t in lst:
            try:
                info = yf.Ticker(t).info
                state = str(info.get("marketState", ""))
                pc, pp = info.get("preMarketChangePercent"), info.get("preMarketPrice")
                if state.startswith("PRE") and pc is not None and pp:
                    c, v, tag = float(pc), float(pp), "프리"
                else:
                    c = float(info.get("regularMarketChangePercent") or 0)
                    v = float(info.get("regularMarketPrice") or 0)
                    tag = ""
                if t == "^TNX" and v > 20:
                    v = v / 10
                items.append({"n": name, "t": t, "c": round(c, 2), "v": round(v, 3 if t == "^TNX" else 2), "tag": tag})
            except Exception as e:
                print("저녁 체크 건너뜀", t, e)
            time.sleep(0.3)
        groups.append({"name": gname, "items": items})

    def avg(i):
        xs = [x["c"] for x in groups[i]["items"]]
        return sum(xs) / len(xs) if xs else 0
    nq = next((x["c"] for x in groups[0]["items"] if x["t"] == "NQ=F"), 0)
    sig = [("나스닥 선물", nq), ("반도체 프리장", avg(1)), ("유럽 증시", avg(2))]
    print("저녁 체크", [(n, round(v, 2)) for n, v in sig])
    return {"at": kst_now().strftime("%Y-%m-%d %H:%M"), "groups": groups,
            "sig": [{"n": n, "c": round(v, 2)} for n, v in sig]}


def fetch_heatmap():
    """미국 주요 종목 등락. 프리장이면 프리장 등락, 아니면 직전 정규장 등락"""
    import yfinance as yf
    items, pre = [], 0
    for sec, ts in HEAT.items():
        for t in ts:
            try:
                info = yf.Ticker(t).info
                cap = info.get("marketCap") or 0
                state = str(info.get("marketState", ""))
                pc = info.get("preMarketChangePercent")
                if state.startswith("PRE") and pc is not None and info.get("preMarketPrice"):
                    chg, pre = float(pc), pre + 1
                else:
                    chg = float(info.get("regularMarketChangePercent") or 0)
                if cap:
                    items.append({"t": t, "s": sec, "cap": round(cap / 1e9, 1), "c": round(chg, 2)})
            except Exception as e:
                print("히트맵 건너뜀", t, e)
            time.sleep(0.3)
    if len(items) < 20:
        raise RuntimeError(f"종목을 {len(items)}개만 받음")
    mode = "pre" if pre > len(items) / 2 else "reg"
    print("히트맵", len(items), "종목,", "프리장" if mode == "pre" else "정규장", "기준")
    return {"mode": mode, "at": kst_now().strftime("%Y-%m-%d %H:%M"), "items": items}


def fetch_macro():
    import yfinance as yf
    prev = load("macro.json", {})          # 실패한 항목은 지난번 자료를 그대로 씀
    prev_items = {i["k"]: i for i in prev.get("items", [])}
    cutoff = (kst_now() - dt.timedelta(days=MACRO_DAYS)).strftime("%Y-%m-%d")
    out = {"updated": kst_now().strftime("%Y-%m-%d %H:%M"), "items": [], "fg": None, "hy": None}

    for key, name, ticker, grp in MACRO:
        try:
            df = yf.Ticker(ticker).history(period="1y", interval="1d", auto_adjust=False)
            df = df.dropna(subset=["Open", "High", "Low", "Close"])
            if df.empty:
                raise ValueError("빈 자료")
            scale = 0.1 if ticker == "^TNX" and float(df["Close"].iloc[-1]) > 20 else 1
            nd = 3 if ticker == "^TNX" else 2
            rows = []
            for d, r in df.iterrows():
                ds = d.strftime("%Y-%m-%d")
                if ds >= cutoff:
                    rows.append([ds] + [round(float(r[c]) * scale, nd) for c in ("Open", "High", "Low", "Close")])
            out["items"].append({"k": key, "n": name, "g": grp, "c": rows})
        except Exception as e:
            print("매크로 건너뜀(지난 자료 사용)", name, e)
            out["items"].append(prev_items.get(key, {"k": key, "n": name, "g": grp, "c": []}))

    try:  # 리튬: 중국 광저우선물거래소 탄산리튬 선물 연결(LC0), 위안/톤 — akshare(시나 금융) 사용
        import akshare as ak
        df = ak.futures_zh_daily_sina(symbol="LC0")
        print("리튬 시험 열:", list(df.columns), "마지막:", df.tail(1).to_dict("records"))
        rows = []
        for _, r in df.iterrows():
            ds = str(r["date"])[:10]
            if ds >= cutoff:
                rows.append([ds] + [round(float(r[c]), 0) for c in ("open", "high", "low", "close")])
        if not rows:
            raise ValueError("빈 자료")
        lith = {"k": "lithium", "n": "탄산리튬 (중국 선물)", "g": "매크로", "c": rows}
    except Exception as e:
        print("리튬 건너뜀(지난 자료 사용)", e)
        lith = prev_items.get("lithium", {"k": "lithium", "n": "탄산리튬 (중국 선물)", "g": "매크로", "c": []})
    pos = next((i + 1 for i, it in enumerate(out["items"]) if it["k"] == "gold"), len(out["items"]))
    out["items"].insert(pos, lith)

    try:  # 하이일드 스프레드 (미국 연준 FRED, 단위 %)
        # FRED는 브라우저처럼 꾸민 요청을 GitHub 서버에서 보내면 응답을 안 해서, 기본 요청으로 받음
        import urllib.request
        text = None
        for i in range(3):
            try:
                with urllib.request.urlopen("https://fred.stlouisfed.org/graph/fredgraph.csv?id=BAMLH0A0HYM2", timeout=60) as f:
                    text = f.read().decode("utf-8")
                break
            except Exception as e:
                print("하이일드 재시도", i + 1, e)
                time.sleep(5 * (i + 1))
        if text is None:
            raise RuntimeError("FRED 응답 없음")
        rows = []
        for row in list(csv.reader(io.StringIO(text)))[1:]:
            if len(row) >= 2 and row[1] not in ("", ".") and row[0] >= cutoff:
                rows.append([row[0], round(float(row[1]), 2)])
        out["hy"] = rows
    except Exception as e:
        print("하이일드 건너뜀(지난 자료 사용)", e)
        out["hy"] = prev.get("hy")

    try:  # CD91 금리 (단위 %) — 네이버 옛 주소는 없어져서(410) 한국은행 ECOS 공개 키(최근 10일)로 받아 쌓음
        seen = {r[0]: r[1] for r in (prev.get("cd") or [])}
        got = 0
        try:
            end_d = kst_now().strftime("%Y%m%d")
            beg_d = (kst_now() - dt.timedelta(days=20)).strftime("%Y%m%d")
            r = get_retry(f"https://ecos.bok.or.kr/api/StatisticSearch/sample/json/kr/1/10/817Y002/D/{beg_d}/{end_d}/010502000")
            j = r.json()
            for row in (j.get("StatisticSearch") or {}).get("row", []):
                t, v = str(row.get("TIME", "")), row.get("DATA_VALUE")
                if len(t) == 8 and v not in (None, ""):
                    seen[f"{t[:4]}-{t[4:6]}-{t[6:]}"] = round(float(v), 2)
                    got += 1
            if not got:
                print("CD91 ECOS 응답:", str(j)[:200])
        except Exception as e:
            print("CD91 ECOS 실패", e)
        if not got:   # 예비: 네이버 모바일
            try:
                r = get_retry("https://m.stock.naver.com/front-api/marketIndex/prices?category=bond&reutersCode=IRR_CD91&page=1&pageSize=60")
                j = r.json()
                lst = j.get("result") if isinstance(j, dict) else None
                lst = lst if isinstance(lst, list) else (lst or {}).get("prices", []) if isinstance(lst, dict) else []
                for x in lst:
                    t = str(x.get("localTradedAt", ""))[:10]
                    v = str(x.get("closePrice", "")).replace(",", "")
                    if len(t) == 10 and v:
                        seen[t] = round(float(v), 2)
                        got += 1
                if not got:
                    print("CD91 네이버 응답:", str(j)[:200])
            except Exception as e:
                print("CD91 네이버 실패", e)
        rows = sorted([k, v] for k, v in seen.items() if k >= cutoff)
        if not rows:
            raise ValueError("빈 자료")
        out["cd"] = rows
        print("CD91", got, "건 새로 받음, 최근", rows[-1])
    except Exception as e:
        print("CD91 건너뜀(지난 자료 사용)", e)
        out["cd"] = prev.get("cd")

    try:  # 공포탐욕지수 (CNN, 비공식)
        r = get_retry("https://production.dataviz.cnn.io/index/fearandgreed/graphdata")
        j = r.json()
        hist = []
        for p in j.get("fear_and_greed_historical", {}).get("data", []):
            ds = dt.datetime.utcfromtimestamp(p["x"] / 1000).strftime("%Y-%m-%d")
            if ds >= cutoff:
                hist.append([ds, round(float(p["y"]), 1)])
        fg = j.get("fear_and_greed", {})
        out["fg"] = {"score": round(float(fg.get("score", 0)), 1), "rating": fg.get("rating", ""), "hist": hist}
    except Exception as e:
        print("공포탐욕 건너뜀(지난 자료 사용)", e)
        out["fg"] = prev.get("fg")

    try:
        out["eve"] = fetch_evening()
    except Exception as e:
        print("저녁 체크 건너뜀(지난 자료 사용)", e)
        out["eve"] = prev.get("eve")
    try:
        out["heat"] = fetch_heatmap()
    except Exception as e:
        print("히트맵 건너뜀(지난 자료 사용)", e)
        out["heat"] = prev.get("heat")
    try:
        out["flows"] = fetch_market_flows()
    except Exception as e:
        print("시장 수급 건너뜀(지난 자료 사용)", e)
        out["flows"] = prev.get("flows")
    try:
        out["fut"] = fetch_futures_flows()
    except Exception as e:
        print("선물 수급 건너뜀(지난 자료 사용)", e)
        out["fut"] = prev.get("fut")

    save("macro.json", out)
    print("매크로 완료")


# ---------------- 수급 ----------------
def business_days():
    """거래일 목록. 장중에도 오늘이 들어가도록 시장 전체 투자자별 거래 자료로 판단"""
    now = kst_now()
    start = (now - dt.timedelta(days=HIST_DAYS * 2)).strftime("%Y%m%d")
    end = now.strftime("%Y%m%d")
    days = set()
    try:
        df = stock.get_market_trading_value_by_date(start, end, "KOSPI")
        days |= {d.strftime("%Y%m%d") for d in df.index}
        time.sleep(SLEEP)
    except Exception as e:
        print("거래일 확인(수급) 실패", e)
    df = stock.get_market_ohlcv(start, end, "005930")
    days |= {d.strftime("%Y%m%d") for d in df.index}
    return sorted(days)[-HIST_DAYS:]


def fetch_day(day, investors):
    """{투자자: {종목코드: (종목명, 시장, 억원)}}"""
    out = {}
    for inv in investors:
        got = {}
        for m in MARKETS:
            df = stock.get_market_net_purchases_of_equities(day, day, m, inv)
            time.sleep(SLEEP)
            for code, row in df.iterrows():
                got[code] = (row["종목명"], m, eok(row["순매수거래대금"]))
        if not got:
            raise SystemExit(f"{day} {inv} 자료를 못 받았어요. KRX_ID / KRX_PW 설정을 확인하세요.")
        out[inv] = got
    return out


def fetch_prices(day):
    """{종목코드: (종가, 등락률, [시가, 고가, 저가, 종가, 거래량])}"""
    out = {}
    for m in MARKETS:
        df = stock.get_market_ohlcv(day, market=m)
        time.sleep(SLEEP)
        for code, r in df.iterrows():
            c = float(r["종가"])
            if c > 0:
                o = float(r["시가"]) or c
                out[code] = (int(c), round(float(r["등락률"]), 2),
                             [int(o), int(float(r["고가"]) or c), int(float(r["저가"]) or c), int(c), int(r["거래량"])])
    return out


def step(prev, v):
    """어제까지 연속 일수(prev)에 오늘 금액(v) 반영. +는 매수 일수, -는 매도 일수"""
    if v > 0:
        return prev + 1 if prev > 0 else 1
    if v < 0:
        return prev - 1 if prev < 0 else -1
    return 0


def apply_day(streaks, day_vals):
    for g, invs in GROUPS.items():
        sums = {}
        for inv in invs:
            for code, (_, _, amt) in day_vals[inv].items():
                sums[code] = sums.get(code, 0) + amt
        cur, new = streaks[g], {}
        for code in set(cur) | set(sums):
            s = step(cur.get(code, 0), round(sums.get(code, 0), 1))
            if s:
                new[code] = s
        streaks[g] = new


INST_COLS = ["금융투자", "보험", "투신", "사모", "은행", "기타금융", "연기금"]


def row_values(r):
    return [eok(r["연기금"]), eok(r["사모"]), eok(r["투신"]),
            eok(sum(r[k] for k in INST_COLS if k in r)), eok(r["외국인"]), eok(r["개인"])]


def fetch_detail(code, days, today):
    """ETF 등 개별 조회 종목용: [날짜, 종가, 등락률, 연기금, 사모, 투신, 기관, 외국인, 개인] (최근이 위)"""
    start = days[-(DETAIL_DAYS + 1)]
    tv = stock.get_market_trading_value_by_date(start, today, code, detail=True)
    time.sleep(SLEEP)
    px = stock.get_market_ohlcv(start, today, code)
    time.sleep(SLEEP)
    flows = {d.strftime("%Y%m%d"): r for d, r in tv.iterrows()}
    closes = [(d.strftime("%Y%m%d"), float(r["종가"])) for d, r in px.iterrows()]
    rows = []
    for i in range(1, len(closes)):
        d, c = closes[i]
        prev = closes[i - 1][1]
        pct = round((c / prev - 1) * 100, 2) if prev else 0.0
        r = flows.get(d)
        rows.append([f"{d[4:6]}/{d[6:]}", int(c), pct] + (row_values(r) if r is not None else [None] * 6))
    return rows[::-1]


WK_DIR = os.path.join(DIR, "wk")   # 주봉 기록: wk/끝두자리.json (완성된 주만), wkcur.json (이번 주)
WK_KEEP = 104                       # 보관 주 수 (2년)
WK_BACKFILL_SEC = 300               # 한 번 실행에서 옛 주봉을 채우는 데 쓰는 최대 시간(초)


def wk_key(d):
    x = dt.datetime.strptime(d, "%Y%m%d")
    return (x - dt.timedelta(days=x.weekday())).strftime("%Y%m%d")


def wk_agg(day_maps):
    """날짜순 [{종목: [시,고,저,종,량]}] → {종목: 한 주 봉}"""
    out = {}
    for m in day_maps:
        for c, b in m.items():
            if not b or not b[3]:
                continue
            w = out.get(c)
            if w is None:
                out[c] = list(b)
            else:
                w[1] = max(w[1], b[1]); w[2] = min(w[2], b[2]); w[3] = b[3]; w[4] += b[4]
    return out


def build_weekly(bars, today):
    t0 = time.time()
    arch = {}
    if os.path.isdir(WK_DIR):
        for f in os.listdir(WK_DIR):
            if not f.endswith(".json"):
                continue
            sh = load(os.path.join("wk", f), {})
            ws = sh.get("w", [])
            for c, arr in sh.get("s", {}).items():
                for i, b in enumerate(arr):
                    if b and i < len(ws):
                        arch.setdefault(ws[i], {})[c] = b
    cur = wk_key(today)
    byw = {}
    for d in sorted(bars):
        byw.setdefault(wk_key(d), []).append(d)
    first_px = min(byw) if byw else cur
    changed = False
    # 1) 일봉 기록(px)에 온전히 들어 있는 지난 주 → 보관
    for w, ds in byw.items():
        if w < cur and w != first_px and w not in arch:
            arch[w] = wk_agg([bars[d] for d in ds]); changed = True
    # 2) 2년 치가 찰 때까지 옛 주를 조금씩 채움 (한 번에 WK_BACKFILL_SEC 초까지)
    target = wk_key((dt.datetime.strptime(today, "%Y%m%d") - dt.timedelta(weeks=WK_KEEP - 1)).strftime("%Y%m%d"))
    oldest = min(arch) if arch else cur
    if oldest > target:
        try:
            end = (dt.datetime.strptime(oldest, "%Y%m%d") - dt.timedelta(days=1)).strftime("%Y%m%d")
            df = stock.get_market_ohlcv(target, end, "005930")
            time.sleep(SLEEP)
            need = {}
            for x in df.index:
                d = x.strftime("%Y%m%d")
                need.setdefault(wk_key(d), []).append(d)
            for w in sorted(need, reverse=True):
                if time.time() - t0 > WK_BACKFILL_SEC:
                    break
                maps = []
                for d in sorted(need[w]):
                    maps.append(bars.get(d) or {c: v[2] for c, v in fetch_prices(d).items()})
                arch[w] = wk_agg(maps); changed = True
                print("주봉 채움", w)
        except Exception as e:
            print("옛 주봉 채우기 실패", e)
    if changed:
        weeks = sorted(w for w in arch if w < cur)[-WK_KEEP:]
        codes = set()
        for w in weeks:
            codes |= set(arch[w])
        shards = {}
        for c in codes:
            shards.setdefault(c[-2:], {})[c] = [arch[w].get(c, 0) for w in weeks]
        os.makedirs(WK_DIR, exist_ok=True)
        for f in os.listdir(WK_DIR):
            if f.endswith(".json") and f[:-5] not in shards:
                os.remove(os.path.join(WK_DIR, f))
        for k, m in shards.items():
            save(os.path.join("wk", k + ".json"), {"w": weeks, "s": m})
    save("wkcur.json", {"w": cur, "d": today, "s": wk_agg([bars[d] for d in byw.get(cur, [])])})
    print("주봉", len([w for w in arch if w < cur]), "주 보관", "(새로 씀)" if changed else "")


def build_lead(bars, ma_days, detail_days, stocks, today, kos_today=None, fl_today=None):
    """주도섹터 탭 자료(lead.json): 섹터 지수 → 코스피 대비 1개월·6개월 상대강도, 국면, 수급, 주간 순위"""
    n = len(ma_days)
    if n < 30:
        return
    # 코스피 종가 (매크로 자료, 빈 날은 직전 값)
    kmap = {}
    for it in load("macro.json", {}).get("items", []):
        if it.get("k") == "kospi":
            kmap = {r[0].replace("-", ""): r[4] for r in it.get("c", [])}
    if kos_today:
        kmap[today] = kos_today
    kos, last = [], None
    for d in ma_days:
        last = kmap.get(d, last)
        kos.append(last)
    if kos[-1] is None or None in kos[:]:
        first = next((x for x in kos if x is not None), None)
        if first is None:
            print("주도섹터 건너뜀: 코스피 자료 없음")
            return
        kos = [x if x is not None else first for x in kos]

    def ret(xs, t, L):
        a = xs[max(0, t - L)]
        return (xs[t] / a - 1) * 100 if a else 0.0

    L6 = n - 6           # 6개월(약 115거래일): 1주 전 순위와 같은 길이로 비교
    flc = {}             # 종목별 최근 20거래일 외국인+기관 순매수(억)
    if fl_today:         # 장중: 오늘 잠정 수급 + 직전 19거래일
        flc = dict(fl_today)
        detail_days = [d for d in detail_days if d != today][-(DETAIL_DAYS - 1):]
    for d in detail_days:
        for c, v in load(os.path.join("days", d + ".json"), {}).items():
            if v and len(v) >= 8:
                flc[c] = flc.get(c, 0) + (v[5] or 0) + (v[6] or 0)

    def stk(c):
        """[코드, 이름, 1일%, 1주%, 1개월%, 20일 평균 거래대금(억), 오늘 거래대금(억), 외+기 20일(억)]"""
        cl = [bars[d][c][3] if c in bars[d] else None for d in ma_days]
        def r(L):
            a, b2 = cl[max(0, n - 1 - L)], cl[-1]
            return round((b2 / a - 1) * 100, 1) if a and b2 else None
        tv20 = [bars[d][c][3] * bars[d][c][4] / 1e8 for d in ma_days[-20:] if c in bars[d]]
        p = (stocks.get(c, {}).get("p") or [0, 0, 0])
        return [c, stocks.get(c, {}).get("n", c), p[1] if p[0] else r(1), r(5), r(20),
                round(sum(tv20) / len(tv20)) if tv20 else 0, round(p[2]), round(flc.get(c, 0))]
    secs = []
    for name, codes in LEAD_SECTORS:
        codes = list(dict.fromkeys(codes))
        idx, ok = [100.0], 0
        for i in range(1, n):
            p0, p1 = bars[ma_days[i - 1]], bars[ma_days[i]]
            rs = [p1[c][3] / p0[c][3] - 1 for c in codes if c in p0 and c in p1 and p0[c][3] > 0]
            idx.append(idx[-1] * (1 + (sum(rs) / len(rs) if rs else 0)))
        mem = [c for c in codes if c in bars[ma_days[-1]]]
        if len(mem) < 2:
            continue
        rets = [idx[i] / idx[i - 1] - 1 for i in range(1, n)]
        down = [r for r in rets[-L6:] if r < 0]
        dd = (sum(r * r for r in down) / len(rets[-L6:])) ** 0.5 if down else 0
        so = (sum(rets[-L6:]) / len(rets[-L6:])) / dd * (252 ** 0.5) if dd else 0
        tv = sum((stocks.get(c, {}).get("p") or [0, 0, 0])[2] for c in mem)
        fl = sum(flc.get(c, 0) for c in mem)          # 기관합계 + 외국인
        # 대장순: 최근 20거래일 평균 거래대금(돈이 가장 많이 몰린 종목)이 큰 순서
        mems = sorted((stk(c) for c in mem), key=lambda x: -x[5])
        ma20 = sum(idx[-20:]) / 20
        ma10 = sum(idx[-10:]) / 10
        secs.append({"n": name, "cnt": len(mem), "idx": idx,
                     "tv": round(tv), "fl": round(fl), "so": round(so, 2),
                     "hot": 1 if (idx[-1] / ma20 - 1) * 100 >= LEAD_HOT else 0,
                     "st": 1 if idx[-1] >= ma10 else 0,
                     "top": [x[0] for x in mems[:5]], "mem": mems})
    if len(secs) < 4:
        return

    def pct(vals):
        """0~100 순위 점수 (100 = 가장 강함)"""
        order = sorted(range(len(vals)), key=lambda i: vals[i])
        out = [0.0] * len(vals)
        for r, i in enumerate(order):
            out[i] = round(r / (len(vals) - 1) * 100)
        return out

    def ranking(t):
        k1, k6 = ret(kos, t, 20), ret(kos, t, L6)
        rel1 = [ret(s["idx"], t, 20) - k1 for s in secs]
        rel6 = [ret(s["idx"], t, L6) - k6 for s in secs]
        p1, p6 = pct(rel1), pct(rel6)
        score = [(a + b) / 2 for a, b in zip(p1, p6)]
        order = sorted(range(len(secs)), key=lambda i: (-score[i], -rel1[i]))
        rank = [0] * len(secs)
        for r, i in enumerate(order):
            # 점수가 같으면 같은 순위
            rank[i] = r + 1 if r == 0 or score[order[r - 1]] != score[i] else rank[order[r - 1]]
        return rel1, rel6, p1, p6, rank

    t = n - 1
    rel1, rel6, p1, p6, rank = ranking(t)
    prev = ranking(t - 5)[4]
    out_secs = []
    for i, s in enumerate(secs):
        ph = ("주도" if p1[i] >= 50 else "둔화") if p6[i] >= 50 else ("부상" if p1[i] >= 50 else "소외")
        ix = s["idx"]
        out_secs.append({"n": s["n"], "cnt": s["cnt"], "rank": rank[i], "prev": prev[i], "ph": ph,
                         "x": p6[i], "y": p1[i],
                         "r1": round(ret(ix, t, 1), 2), "r5": round(ret(ix, t, 5), 2),
                         "r20": round(ret(ix, t, 20), 2), "r6": round(ret(ix, t, L6), 2),
                         "rel1": round(rel1[i], 1), "rel6": round(rel6[i], 1),
                         "tv": s["tv"], "fl": s["fl"], "so": s["so"], "hot": s["hot"], "st": s["st"],
                         "a20": 1 if ix[-1] > sum(ix[-20:]) / 20 else 0,
                         "a120": 1 if ix[-1] > sum(ix) / len(ix) else 0,
                         "a20p": 1 if ix[-6] > sum(ix[-25:-5]) / 20 else 0,
                         "a120p": 1 if ix[-6] > sum(ix[:-5]) / (n - 5) else 0,
                         "top": [[c, stocks.get(c, {}).get("n", c)] for c in s["top"]], "mem": s["mem"]})
    out_secs.sort(key=lambda x: (x["rank"], -x["rel1"]))

    # 주간 순위: 매주 마지막 거래일의 1개월(20거래일) 수익률 순위
    ends = []
    for i, d in enumerate(ma_days):
        if i < 20:
            continue
        wk = dt.date(int(d[:4]), int(d[4:6]), int(d[6:])).isocalendar()[:2]
        if ends and ends[-1][1] == wk:
            ends[-1] = (i, wk)
        else:
            ends.append((i, wk))
    ends = ends[-LEAD_WEEKS:]
    wk = {s["n"]: [] for s in secs}
    for i, _ in ends:
        r = [ret(s["idx"], i, 20) for s in secs]
        order = sorted(range(len(secs)), key=lambda j: -r[j])
        for pos, j in enumerate(order):
            wk[secs[j]["n"]].append(pos + 1)

    kc = kos[-1]
    save("lead.json", {
        "date": f"{today[:4]}-{today[4:6]}-{today[6:]}",
        "updated": kst_now().strftime("%Y-%m-%d %H:%M"),
        "flt": 1 if fl_today else 0,
        "final": not (today == kst_now().strftime("%Y%m%d") and kst_now().strftime("%H%M") < "1600"),
        "kospi": [round(kc, 2), round((kc / kos[-2] - 1) * 100, 2) if kos[-2] else 0],
        "nstk": len({c for s in secs for c in s["top"]} | {c for _, cs in LEAD_SECTORS for c in cs if c in bars[ma_days[-1]]}),
        "k1": round(ret(kos, t, 20), 1), "k6": round(ret(kos, t, L6), 1), "l6": L6,
        "secs": out_secs,
        "weeks": [f"{ma_days[i][4:6]}/{ma_days[i][6:]}" for i, _ in ends],
        "wk": wk,
    })
    print("주도섹터", len(out_secs), "개, 1위:", out_secs[0]["n"])


def run_flows():
    days = business_days()
    try:
        first = fetch_day(days[-1], INVESTORS)
    except SystemExit as e:
        # 장 마감 직전·직후 등 거래소가 종목별 자료를 잠시 안 주는 때가 있음 → 직전 거래일 기준으로 만듦
        print("오늘 종목별 자료가 아직 없어 직전 거래일 기준으로 만들어요:", e)
        days = days[:-1]
        first = fetch_day(days[-1], INVESTORS)
    today = days[-1]
    detail_days = days[-DETAIL_DAYS:]
    cache = {today: first}

    # 1) 날짜별 파일 (전 종목 종가·등락률·투자자별 금액) — 오늘은 매번 새로, 지난 날은 없을 때만
    for d in detail_days:
        path = os.path.join(DAYS_DIR, d + ".json")
        if d != today and os.path.exists(path):
            continue
        print("날짜별 파일", d)
        vals = cache.get(d) or fetch_day(d, INVESTORS)
        cache[d] = vals
        prices = fetch_prices(d)
        rec = {}
        for code in set(prices) | set(vals[INVESTORS[0]]):
            px = prices.get(code, (None, None))
            rec[code] = [px[0], px[1]] + [vals[inv].get(code, (0, 0, 0))[2] for inv in INVESTORS]
        save(os.path.join("days", d + ".json"), rec)
    if os.path.isdir(DAYS_DIR):
        for f in os.listdir(DAYS_DIR):
            if f.endswith(".json") and f[:-5] not in detail_days:
                os.remove(os.path.join(DAYS_DIR, f))

    # 1-2) 일봉 기록 [시가, 고가, 저가, 종가, 거래량] (정배열·역배열, 매수·매도 신호용)
    #      오늘은 매번 새로, 지난 날은 없거나 예전 형식(종가만)일 때만 받기
    ma_days = days[-MA_DAYS:]
    bars = {}
    for d in ma_days:
        path = os.path.join(PX_DIR, d + ".json")
        if d != today and os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                got = json.load(f)
            if got and isinstance(next(iter(got.values())), list):
                bars[d] = got
                continue
        print("일봉 기록", d)
        bars[d] = {c: v[2] for c, v in fetch_prices(d).items()}
        save(os.path.join("px", d + ".json"), bars[d])
    closes = {d: {c: b[3] for c, b in m.items()} for d, m in bars.items()}
    if os.path.isdir(PX_DIR):
        for f in os.listdir(PX_DIR):
            if f.endswith(".json") and f[:-5] not in ma_days:
                os.remove(os.path.join(PX_DIR, f))

    def align(code):
        """5·10·20·60·120일선 기준.
        1: 5>10>20>60>120 완전 정배열, -1: 완전 역배열,
        2/-2: 완전하진 않을 때 20일선이 60일선 위/아래, 0: 판단 불가(상장 120일 미만 등)"""
        xs = [closes[d][code] for d in ma_days if code in closes.get(d, {})]
        if len(xs) < MA_DAYS:
            return 0
        m = [sum(xs[-n:]) / n for n in (5, 10, 20, 60, 120)]
        if all(m[i] > m[i + 1] for i in range(4)):
            return 1
        if all(m[i] < m[i + 1] for i in range(4)):
            return -1
        return 2 if m[2] > m[3] else -2

    def signal(code, a, flows, upto=None):
        """박병창 매매 원칙을 일봉으로 단순화한 신호.
        upto: 이 날짜 목록까지의 일봉으로 계산(과거 신호 다시 계산용). 없으면 오늘 기준.
        반환 [B/S/W/L, 원칙 번호, 이유, 손절가(없으면 0), 손바뀜★(1/0)] 또는 None"""
        bs = [bars[d][code] for d in (upto or ma_days) if code in bars.get(d, {})]
        if len(bs) < 25:
            return None
        o, h, l, c, v = bs[-1]
        if c * v < 1e9:                                # 거래대금 10억 원 미만 제외
            return None
        cs, vs = [b[3] for b in bs], [b[4] for b in bs]
        ma5, ma20 = sum(cs[-5:]) / 5, sum(cs[-20:]) / 20
        prev_ma5, prev_ma20 = sum(cs[-6:-1]) / 5, sum(cs[-21:-1]) / 20
        vavg = (sum(vs[-21:-1]) / 20) or 1
        vr = v / vavg                                  # 거래량 배수 (20일 평균 대비)
        body, upper = c - o, h - max(o, c)
        prev_high = max(b[1] for b in bs[-21:-1])      # 직전 20일 고점
        prev_c = cs[-2]
        yang = c > o
        smart = (flows[3] + flows[4]) if flows else 0  # 기관합계 + 외국인
        indiv = flows[5] if flows else 0
        star = 1 if (smart > 0 and indiv < 0) else 0
        half = int(o + body / 2)                       # 황소 50% 룰: 양봉 몸통 절반

        # ---- 매도 ----
        # 매도① 가짜 돌파(개미 낚시): 어제 직전 20일 고점을 넘었는데, 오늘 대량 음봉으로 그 아래로 복귀
        prev_high2 = max(b[1] for b in bs[-22:-2])
        if prev_c > prev_high2 and c < prev_high2 and not yang and vr >= 1.5:
            return ["S", 1, "전고점 돌파 실패(가짜 돌파)", 0, 0]
        if c > ma5:
            # 매도①-1 고점 대량 윗꼬리 (외인·기관이 받아낸 윗꼬리는 매집형으로 보고 제외)
            if vr >= 2 and upper >= 2 * abs(body) and upper >= c * 0.02 and smart <= 0:
                if yang:   # 양봉 윗꼬리는 매도가 아니라 '주의' (다음 날 고가 돌파 여부 확인)
                    return ["W", 1, "고점 대량 윗꼬리 양봉", h, 0]
                return ["S", 1, "고점 대량 윗꼬리 음봉", 0, 0]
            # 매도①-2 시가 이탈: 갭 상승 출발 후 음봉 마감
            if o >= prev_c * 1.02 and c < o and vr >= 1.5 and smart <= 0:
                return ["S", 1, "갭 상승 후 시가 이탈 음봉", 0, 0]
            # 매도①-3 거래량 없는 상승: 3일 연속 상승인데 거래량은 3일 연속 감소
            if cs[-1] > cs[-2] > cs[-3] > cs[-4] and vs[-1] < vs[-2] < vs[-3] and vr < 0.8:
                return ["S", 1, "거래량 없는 상승", 0, 0]
        # 매도② 20일선 이탈 — 20일선이 오르던 중이면 '추세 붕괴', 평평하면(박스권) '주의'
        ma20_5ago = sum(cs[-25:-5]) / 20
        rising = ma20 > ma20_5ago * 1.01
        if c < ma20 and prev_c >= prev_ma20 and not yang and vr >= 1.2:
            if rising:
                return ["S", 2, "오르던 20일선을 음봉으로 이탈", 0, 0]
            return ["W", 2, "평평한 20일선(박스권) 음봉 이탈", l, 0]
        # 매도② 확정: 어제 20일선을 음봉으로 이탈했고, 오늘 그 봉의 저가까지 깨짐
        yo, yh, yl, yc, yv = bs[-2]
        ma20_prev2 = sum(cs[-22:-2]) / 20
        if yc < prev_ma20 and cs[-3] >= ma20_prev2 and yc < yo and c < yl and c < ma20:
            return ["S", 2, "20일선 이탈 후 이탈 봉 저가까지 붕괴", 0, 0]
        # 매도② 5일선 -3% 이상 이탈 + 거래량 증가
        if c < ma5 * 0.97 and prev_c >= prev_ma5 and vr >= 1.2:
            return ["S", 2, "5일선 3% 넘게 이탈, 거래량 증가", 0, 0]

        # ---- 매수 ----
        if c > ma5 and yang:
            # 매수①-1 20일 고점 돌파 + 거래량 2배
            if c > prev_high and vr >= 2:
                return ["B", 1, "20일 고점 대량 돌파", half, star]
            # 매수①-2 5일선 눌림 후 양봉 반등
            if l <= ma5 * 1.01 and ma5 > ma20:
                return ["B", 1, "5일선 눌림 후 양봉 반등", int(ma5), star]
        # 매수② 5~20일선 사이, 20일선 지지 + 거래량 0.7배 이하
        if ma5 > ma20 and ma20 <= c <= ma5 and l >= ma20 * 0.99 and vr <= 0.7:
            return ["B", 2, "20일선 지지 눌림목", int(ma20), star]
        # 매수③ 20일선 아래, 거래량 3배 + 3% 넘는 장대양봉
        if c < ma20 and vr >= 3 and yang and c >= o * 1.03:
            # 보조 규칙(박병창 원칙 아님): 고가가 내려오는 20일선에 닿고 종가는 그 아래 → 저항에 막힘, '주의'
            if h >= ma20 * 0.995 and ma20 < ma20_5ago:
                return ["W", 3, "보조 규칙: 내려오는 20일선 저항에 막힘", int(ma20), star]
            return ["B", 3, "바닥권 대량 장대양봉", half, star]
        # 바닥 관찰 (매수③ 준비): 역배열 하락 중 밑꼬리 긴 캔들·십자형, 최근 5일 저점을 더 안 낮춤
        rng = h - l
        lower = min(o, c) - l
        if c < ma20 and a < 0 and rng > 0 and l >= min(b[2] for b in bs[-6:-1]):
            if (lower >= 2 * abs(body) and lower >= c * 0.02) or abs(body) <= rng * 0.1:
                return ["L", 3, "바닥권 밑꼬리·십자형, 저점 안 낮춤", 0, star]
        return None

    # 2) 연속 일수: 어제까지는 저장해 두고 이어서 계산, 오늘 값은 매번 새로 반영
    #    (같은 날 다시 실행해도 두 번 세지 않도록)
    state = load("state.json", {})
    if state.get("date") not in days[:-1]:
        state = {"date": None, "s": {g: {} for g in GROUPS}}
    for g in GROUPS:
        state["s"].setdefault(g, {})
    for d in [d for d in days[:-1] if state["date"] is None or d > state["date"]]:
        print("연속 일수 계산", d)
        apply_day(state["s"], cache.get(d) or fetch_day(d, TRACK))
        state["date"] = d
    save("state.json", state)
    final = {g: dict(v) for g, v in state["s"].items()}
    apply_day(final, cache[today])

    # 3) 종목별 오늘 값 + 그룹별 연속 일수
    gkeys = list(GROUPS)
    stocks = {}
    for i, inv in enumerate(INVESTORS):
        for code, (name, m, amt) in cache[today][inv].items():
            s = stocks.setdefault(code, {"n": name, "m": m, "v": [0] * len(INVESTORS)})
            s["v"][i] = amt
    for code, s in stocks.items():
        s["s"] = [final[g].get(code, 0) for g in gkeys]
        s["a"] = align(code)
        g = signal(code, s["a"], s["v"])
        if g:
            s["g"] = g
        cl = [bars[d][code][3] for d in ma_days if code in bars.get(d, {})]
        if len(cl) >= 20:
            s["m"] = [round(sum(cl[-5:]) / 5), round(sum(cl[-20:]) / 20)]   # 5일선, 20일선 (보유 종목 점검용)
            if len(cl) >= 60:
                s["m"].append(round(sum(cl[-60:]) / 60))                     # 60일선
            if len(cl) >= 120:
                s["m"].append(round(sum(cl[-120:]) / 120))                   # 120일선
        # 손절 기준③: 최근 20거래일 안에서 가장 가까운 장대양봉(몸통 4% 이상)의 몸통 절반
        for d in reversed(ma_days[-20:]):
            b = bars.get(d, {}).get(code)
            if b and b[0] and b[3] > b[0] and (b[3] - b[0]) / b[0] >= 0.04:
                s["bh"] = [f"{int(d[4:6])}/{int(d[6:8])}", int(b[0] + (b[3] - b[0]) / 2)]
                break
        tb = bars.get(today, {}).get(code)
        pb = bars.get(ma_days[-2], {}).get(code) if len(ma_days) > 1 else None
        if tb:
            prev20 = [bars[d][code] for d in ma_days[-21:-1] if code in bars.get(d, {})]
            avg_tv = sum(b[3] * b[4] for b in prev20) / len(prev20) if prev20 else 0
            s["p"] = [tb[3], round((tb[3] / pb[3] - 1) * 100, 2) if pb and pb[3] else 0,
                      round(tb[3] * tb[4] / 1e8),      # 종가, 등락률, 거래대금(억)
                      round(tb[3] * tb[4] / avg_tv * 100) if avg_tv else 0]   # 거래대금 / 최근 20일 평균 (%)

    # 4) watchlist.json 에만 있는 종목(ETF 등)은 따로 받기
    extra = {}
    for w in load("watchlist.json", []):
        code = w.get("code", "")
        if not code or code in stocks:
            continue
        try:
            df = stock.get_market_trading_value_by_date(days[0], today, code, detail=True)
            time.sleep(SLEEP)
            if df.empty or df.index[-1].strftime("%Y%m%d") != today:
                continue
            ss = {g: 0 for g in gkeys}
            for _, r in df.iterrows():
                for g, invs in GROUPS.items():
                    ss[g] = step(ss[g], round(sum(eok(r[i]) for i in invs), 1))
            stocks[code] = {"n": w.get("name", code), "m": "기타",
                            "v": row_values(df.iloc[-1]), "s": [ss[g] for g in gkeys]}
            extra[code] = fetch_detail(code, days, today)
        except Exception as e:
            print("건너뜀", code, e)
    save("extra.json", extra)

    # 5) 탭별 연속 순매수 / 순매도 순위: 연속 일수 → 당일 금액
    def gval(s, g):
        return round(sum(s["v"][INVESTORS.index(i)] for i in GROUPS[g]), 1)

    lists = {}
    for gi, g in enumerate(gkeys):
        buy = [c for c, s in stocks.items() if s["s"][gi] > 0 and gval(s, g) >= MIN_AMT]
        buy.sort(key=lambda c: (-stocks[c]["s"][gi], -gval(stocks[c], g)))
        sell = [c for c, s in stocks.items() if s["s"][gi] < 0 and gval(s, g) <= -MIN_AMT]
        sell.sort(key=lambda c: (stocks[c]["s"][gi], gval(stocks[c], g)))
        lists[g] = {"buy": buy[:TOP_N], "sell": sell[:TOP_N]}

    # 과거 신호 다시 계산 (최근 DETAIL_DAYS 거래일) — 종목 상세 차트에 신호 난 날을 표시
    pos = {d: i for i, d in enumerate(ma_days)}
    hist_days = [d for d in detail_days if d in pos and d != today]
    hist_flows = {d: load(os.path.join("days", d + ".json"), {}) for d in hist_days}
    for code, s in stocks.items():
        hs = []
        for d in hist_days:
            fl = hist_flows[d].get(code)
            g = signal(code, 0, fl[2:8] if fl and len(fl) >= 8 else None, ma_days[:pos[d] + 1])
            if g:
                hs.append([f"{d[4:6]}/{d[6:]}", g[0], g[1]])
        if s.get("g"):
            hs.append([f"{today[4:6]}/{today[6:]}", s["g"][0], s["g"][1]])
        if hs:
            s["h"] = hs

    # 업종별 흐름 + 업종 동조화 (박병창 5번 원칙)
    sectors = []
    for name, codes in SECTORS:
        mem = [c for c in codes if c in stocks and stocks[c].get("p")]
        if not mem:
            continue
        tv_sum = sum(stocks[c]["p"][2] for c in mem)
        if tv_sum > 0:
            chg = sum(stocks[c]["p"][1] * stocks[c]["p"][2] for c in mem) / tv_sum   # 거래대금 가중 평균
        else:
            chg = sum(stocks[c]["p"][1] for c in mem) / len(mem)
        up = sum(1 for c in mem if stocks[c]["p"][1] > 0)
        strong = chg >= SYNC_CHG and up / len(mem) >= SYNC_UP
        top = sorted(mem, key=lambda c: -stocks[c]["p"][2])
        sectors.append({"n": name, "tv": round(tv_sum), "chg": round(chg, 2), "up": up, "cnt": len(mem),
                        "strong": 1 if strong else 0, "codes": top})
        for c in mem:
            secs_c = stocks[c].setdefault("secs", [])     # 여러 업종에 속하면 모두 기록 (예: 기계·로봇)
            if name not in secs_c:
                secs_c.append(name)
            stocks[c]["sec"] = "·".join(secs_c)
            if strong:
                stocks[c]["sy"] = 1
    sectors.sort(key=lambda x: -x["tv"])
    semi = build_semi(stocks, today)
    try:
        build_lead(bars, ma_days, detail_days, stocks, today)
    except Exception as e:
        print("주도섹터 건너뜀", e)
    print("업종", len(sectors), "개, 동반 강세:", [x["n"] for x in sectors if x["strong"]])
    try:
        build_weekly(bars, today)
    except Exception as e:
        print("주봉 건너뜀", e)

    # 저녁 확정 자료일 때만 오늘 신호를 기록하고 성적표 갱신
    is_final = not (today == kst_now().strftime("%Y%m%d") and kst_now().strftime("%H%M") < "1600")
    if is_final:
        log = []
        for c, x in stocks.items():
            g = x.get("g")
            if g and x.get("p"):
                log.append([c, x["n"], g[0], g[1], g[2], g[3] if len(g) > 4 else 0,
                            g[4] if len(g) > 4 else 0, x["p"][0], x.get("a", 0)])
        save(os.path.join("signals", today + ".json"), log)
        files = sorted(f for f in os.listdir(SIG_DIR) if f.endswith(".json"))
        for f in files[:-SIG_KEEP]:
            os.remove(os.path.join(SIG_DIR, f))
    try:
        build_perf(bars, ma_days, today)
    except Exception as e:
        print("성적표 건너뜀", e)

    # 매매 신호 목록: 거래대금 큰 순서, 각 30개
    def tv(c):
        return (stocks[c].get("p") or [0, 0, 0])[2]
    sig = {"buy": sorted([c for c, x in stocks.items() if x.get("g") and x["g"][0] == "B"], key=lambda c: -tv(c))[:30],
           "sell": sorted([c for c, x in stocks.items() if x.get("g") and x["g"][0] == "S"], key=lambda c: -tv(c))[:30],
           "warn": sorted([c for c, x in stocks.items() if x.get("g") and x["g"][0] == "W"], key=lambda c: -tv(c))[:30],
           "bottom": sorted([c for c, x in stocks.items() if x.get("g") and x["g"][0] == "L"], key=lambda c: -tv(c))[:30]}
    print("매매 신호", len(sig["buy"]), "매수 /", len(sig["sell"]), "매도 /", len(sig["warn"]), "주의")

    save("data.json", {
        "date": f"{today[:4]}-{today[4:6]}-{today[6:]}",
        "updated": kst_now().strftime("%Y-%m-%d %H:%M"),
        # 오늘 자료를 장 마감(15:30) 뒤에 받았으면 확정, 장중이면 잠정
        "final": not (today == kst_now().strftime("%Y%m%d") and kst_now().strftime("%H%M") < "1600"),
        "minAmt": MIN_AMT,
        "groups": gkeys,
        "days": detail_days[::-1],
        "stocks": stocks,
        "lists": lists,
        "sig": sig,
        "sectors": sectors,
        "semi": semi,
    })

    for old in ("history.json", "detail.json"):   # 예전 방식 파일 정리
        p = os.path.join(DIR, old)
        if os.path.exists(p):
            os.remove(p)
    print("수급 완료", today, len(stocks), "종목")


PERF_FLAT = 1.0   # 성적표: 다음 날 ±1% 안쪽은 보합
SEMI_FILE = "semi.json"   # 반도체 업종 외국인 수급 기록 (실행 시간대별)


def semi_slot(hm):
    """실행 시각을 비교용 시간대로 묶기"""
    if hm < "1300":
        return "11"
    if hm < "1600":
        return "14"
    if hm < "1800":
        return "16"
    return "19"


def build_semi(stocks, today):
    """반도체 업종(앱 업종 목록) 외국인·기관·개인 순매수 합계 + 과거 같은 시간대와 비교한 순위"""
    try:
        codes = dict(SECTORS)["반도체"]
        mem = [c for c in codes if c in stocks and stocks[c].get("v") and stocks[c].get("p")]
        if not mem:
            return None
        f = round(sum(stocks[c]["v"][4] for c in mem))
        i = round(sum(stocks[c]["v"][3] for c in mem))
        p = round(sum(stocks[c]["v"][5] for c in mem))
        tv = sum(stocks[c]["p"][2] for c in mem)
        chg = round(sum(stocks[c]["p"][1] * stocks[c]["p"][2] for c in mem) / tv, 2) if tv else 0
        now = kst_now()
        live = today == now.strftime("%Y%m%d")
        slot = semi_slot(now.strftime("%H%M")) if live else "19"
        hist = load(SEMI_FILE, {})
        if os.path.isdir(DAYS_DIR):     # 처음엔 날짜별 파일로 지난날 장 마감 값을 채워 둠
            for fn in sorted(os.listdir(DAYS_DIR)):
                d = fn[:-5]
                if not fn.endswith(".json") or d >= today or "19" in hist.get(d, {}):
                    continue
                rec = load(os.path.join("days", fn), {})
                rows = [rec[c] for c in codes if c in rec and rec[c][1] is not None]
                if rows:
                    hist.setdefault(d, {})["19"] = [round(sum(r[6] for r in rows)), round(sum(r[5] for r in rows)),
                                                    round(sum(r[7] for r in rows)), round(sum(r[1] for r in rows) / len(rows), 2)]
        hist.setdefault(today, {})[slot] = [f, i, p, chg]
        keep = sorted(hist)[-90:]
        hist = {d: hist[d] for d in keep}
        save(SEMI_FILE, hist)
        same = [(d, v[slot]) for d, v in hist.items() if slot in v]
        same.sort(key=lambda x: x[1][0])               # 외국인 순매도가 큰(가장 마이너스) 순서
        rank = next((k + 1 for k, (d, _) in enumerate(same) if d == today), None)
        tops = []
        for d, v in same[:5]:
            fin = hist[d].get("19") or hist[d].get("16")
            tops.append([d, v[0], v[3], fin[0] if fin and d != today else None, fin[3] if fin and d != today else None])
        print("반도체 외국인", f, "억, 순위", rank, "/", len(same))
        return {"at": now.strftime("%H:%M") if live else "장 마감", "slot": slot, "f": f, "i": i, "p": p, "chg": chg,
                "rank": rank, "days": len(same), "tops": tops, "cnt": len(mem)}
    except Exception as e:
        print("반도체 외국인 체크 건너뜀", e)
        return None


def build_perf(bars, ma_days, today):
    """지난 신호 기록을 실제 이후 주가와 비교해 성적표(perf.json) 만들기"""
    if not os.path.isdir(SIG_DIR):
        return
    idx = {d: i for i, d in enumerate(ma_days)}
    stats, recent, stats_ar = {}, [], {}
    for f in sorted(os.listdir(SIG_DIR)):
        d = f[:-5]
        if d >= today or d not in idx:
            continue
        nxt = ma_days[idx[d] + 1: idx[d] + 6]          # 신호 다음 5거래일
        if not nxt:
            continue
        for rec in load(os.path.join("signals", f), []):
            code, name, typ, n, reason, stop, star, entry = rec[:8]
            ar = rec[8] if len(rec) > 8 else 0
            bs = [bars[x][code] for x in nxt if code in bars.get(x, {})]
            if not bs or not entry:
                continue
            r1 = (bs[0][3] / entry - 1) * 100
            r5 = (bs[-1][3] / entry - 1) * 100
            mh = (max(b[1] for b in bs) / entry - 1) * 100
            ml = (min(b[2] for b in bs) / entry - 1) * 100
            hit_stop = 1 if (stop and min(b[2] for b in bs) <= stop) else 0
            # 채점: 다음 날 ±1% 안쪽은 보합(승률에서 제외), 그보다 맞는 방향이면 맞음
            up = typ in ("B", "L")
            if abs(r1) < PERF_FLAT:
                res = 0
            else:
                res = 1 if ((r1 > 0) if up else (r1 < 0)) else -1
            key = f"{typ}{n}" + ("★" if star else "")
            keys = [(stats, key)]
            if ar:
                keys.append((stats_ar, key + "|" + ("정" if ar > 0 else "역")))
            for tbl, k in keys:
                st = tbl.setdefault(k, {"n": 0, "win": 0, "lose": 0, "flat": 0, "r1": 0.0, "r5": 0.0, "stop": 0})
                st["n"] += 1
                st["win"] += 1 if res == 1 else 0
                st["lose"] += 1 if res == -1 else 0
                st["flat"] += 1 if res == 0 else 0
                st["r1"] += r1
                st["r5"] += r5
                st["stop"] += hit_stop
            recent.append([d, code, name, typ, n, star, reason, round(r1, 2), round(r5, 2),
                           round(mh, 2), round(ml, 2), hit_stop, len(bs), ar, res])
    for st in list(stats.values()) + list(stats_ar.values()):
        st["r1"] = round(st["r1"] / st["n"], 2)
        st["r5"] = round(st["r5"] / st["n"], 2)
    recent.sort(key=lambda r: r[0], reverse=True)
    save("perf.json", {"at": kst_now().strftime("%Y-%m-%d %H:%M"), "stats": stats, "stats_ar": stats_ar,
                       "recent": recent[:150]})
    print("성적표", sum(s["n"] for s in stats.values()), "건")


PRE_US = [("엔비디아", "NVDA"), ("마이크론", "MU"), ("SK하이닉스 ADR", "SKHY"), ("AMD", "AMD"),
          ("브로드컴", "AVGO"), ("TSMC", "TSM"), ("반도체 ETF", "SOXX"), ("나스닥100 선물", "NQ=F")]


def fetch_pre_us():
    """개장 전 체크: 미국 주요 반도체의 정규장 등락 + 시간외(애프터마켓) 등락"""
    import yfinance as yf
    out = []
    for name, t in PRE_US:
        try:
            info = yf.Ticker(t).info
            reg = float(info.get("regularMarketChangePercent") or 0)
            post = info.get("postMarketChangePercent")
            out.append({"n": name, "t": t, "reg": round(reg, 2),
                        "post": round(float(post), 2) if post is not None else None})
        except Exception as e:
            print("개장 전 체크 건너뜀", t, e)
        time.sleep(0.3)
    return out


def run_morning():
    """아침 실행 (08:00~11:00): 미국 시간외(개장 전 체크) + 시초가 30분 점검 + 아침 업종 흐름 → morning.json"""
    now = kst_now()
    today = now.strftime("%Y%m%d")
    hm = now.strftime("%H%M")
    prev_m = load("morning.json", {})
    out = {"date": f"{today[:4]}-{today[4:6]}-{today[6:]}", "at": now.strftime("%Y-%m-%d %H:%M"),
           "items": {}, "sectors": []}
    try:
        out["pre"] = fetch_pre_us()
        out["pre_at"] = out["at"]
    except Exception as e:
        print("개장 전 체크 실패", e)
    if hm < "0900":                       # 장 시작 전: 개장 전 체크만
        if prev_m.get("date") == out["date"]:
            out["items"], out["sectors"] = prev_m.get("items", {}), prev_m.get("sectors", [])
        save("morning.json", out)
        print("개장 전 체크 완료 (장 시작 전이라 시초가 점검은 9시 이후 실행에서)")
        return

    files = sorted(f[:-5] for f in os.listdir(PX_DIR) if f.endswith(".json") and f[:-5] < today)[-20:]
    hist = [load(os.path.join("px", d + ".json"), {}) for d in files]
    if not hist:
        raise SystemExit("어제까지 일봉 기록이 없어요. 저녁 실행이 한 번은 돌아야 해요.")
    prev = hist[-1]
    cur = fetch_prices(today)
    if not cur:
        raise SystemExit("오늘 시세를 아직 못 받았어요.")
    items = {}
    for code, (_, _, b) in cur.items():
        pb = prev.get(code)
        if not isinstance(pb, list):
            continue
        o, h, l, c, v = b
        pc = pb[3]
        if not o or not pc:
            continue
        vs = [x[code][4] for x in hist if isinstance(x.get(code), list)]
        vavg = sum(vs) / len(vs) if vs else 0
        gap = (o / pc - 1) * 100                 # 갭(전일 종가 대비 시가)
        fo = (c / o - 1) * 100                   # 시가 대비 현재가
        vr = v / vavg if vavg else 0             # 지금까지 거래량 / 평소 하루 거래량
        if c >= o and l >= o * 0.99:
            st = 1                               # 시초가 지지 = 상승 의지
        elif c >= o * 1.01:
            st = 3                               # 장 초반 시초가 아래로 눌렸다가 다시 뚫고 올라감 (1원칙 진입 타이밍)
        elif c < o * 0.99:
            st = -2 if gap >= 2 else -1          # 갭 띄운 뒤 시가 이탈 = 차익 매물
        else:
            st = 0                               # 시초가 근처
        items[code] = [round(gap, 2), round(fo, 2), round(vr, 2), st, int(o), int(c),
                       round((c / pc - 1) * 100, 2),        # 전일 대비 등락률
                       round(c * v / 1e8),                  # 지금까지 거래대금(억)
                       int(pc)]                             # 어제 종가
    out["items"] = items

    # 코스피·코스닥: 오늘 장중 지수(잠정 캔들) + 시장 전체 투자자별 수급(잠정)
    try:
        out["mflows"] = fetch_market_flows()
    except Exception as e:
        print("아침 시장 수급 실패", e)
    try:
        import yfinance as yf
        midx = {}
        for key, t in (("kospi", "^KS11"), ("kosdaq", "^KQ11")):
            h = yf.Ticker(t).history(period="5d", interval="1d")
            midx[key] = [[d.strftime("%Y-%m-%d"), round(float(r["Open"]), 2), round(float(r["High"]), 2),
                          round(float(r["Low"]), 2), round(float(r["Close"]), 2)] for d, r in h.iterrows()]
        out["midx"] = midx
    except Exception as e:
        print("아침 지수 실패", e)

    # 아침 업종별 흐름 (가격·거래대금만, 수급은 아침엔 없음)
    secs = []
    for name, codes in SECTORS:
        mem = [c for c in codes if c in items]
        if not mem:
            continue
        tv_sum = sum(items[c][7] for c in mem)
        chg = (sum(items[c][6] * items[c][7] for c in mem) / tv_sum) if tv_sum else \
              sum(items[c][6] for c in mem) / len(mem)
        up = sum(1 for c in mem if items[c][6] > 0)
        secs.append({"n": name, "tv": tv_sum, "chg": round(chg, 2), "up": up, "cnt": len(mem),
                     "strong": 1 if (chg >= SYNC_CHG and up / len(mem) >= SYNC_UP) else 0,
                     "codes": sorted(mem, key=lambda c: -items[c][7])})
    out["sectors"] = sorted(secs, key=lambda x: -x["tv"])
    save("morning.json", out)
    print("아침 체크 완료", len(items), "종목, 업종", len(secs), "개")


def lead_intraday():
    """아침 실행용: 오늘 장중 가격으로 주도섹터(lead.json)만 당일 버전으로 다시 만듦 (수급은 전일까지)"""
    today = kst_now().strftime("%Y%m%d")
    prices = fetch_prices(today)
    if len(prices) < 1000:
        print("주도섹터(장중) 건너뜀: 오늘 가격 없음(휴장일?)")
        return
    tb = {c: v[2] for c, v in prices.items()}
    if sum(1 for b in tb.values() if b[4]) < 500:
        print("주도섹터(장중) 건너뜀: 아직 거래 전")
        return
    files = sorted(f[:-5] for f in os.listdir(PX_DIR) if f.endswith(".json") and f[:-5] < today)
    ma_days = (files + [today])[-MA_DAYS:]
    bars = {d: load(os.path.join("px", d + ".json"), {}) for d in ma_days if d != today}
    bars[today] = tb
    detail_days = sorted(f[:-5] for f in os.listdir(DAYS_DIR) if f.endswith(".json"))[-DETAIL_DAYS:]
    stocks = {}
    for c, x in load("data.json", {}).get("stocks", {}).items():
        stocks[c] = {"n": x.get("n", c)}
    for c, v in prices.items():
        stocks.setdefault(c, {"n": c})["p"] = [v[0], v[1], v[2][3] * v[2][4] / 1e8]
    kos = None
    try:
        df = stock.get_index_ohlcv(today, today, "1001")
        if len(df):
            kos = float(df["종가"].iloc[-1])
    except Exception as e:
        print("코스피(장중) pykrx 실패", e)
    if not kos:
        try:
            import yfinance as yf
            h = yf.Ticker("^KS11").history(period="5d", interval="1d")
            if len(h) and h.index[-1].strftime("%Y%m%d") == today:
                kos = float(h["Close"].iloc[-1])
        except Exception as e:
            print("코스피(장중) yfinance 실패", e)
    if not kos:
        print("주도섹터(장중) 건너뜀: 오늘 코스피 없음")
        return
    fl = None
    try:                 # 오늘 장중 종목별 외국인·기관 순매수(잠정)
        got = fetch_day(today, ["기관합계", "외국인"])
        fl = {}
        for inv in ("기관합계", "외국인"):
            for c, v in got[inv].items():
                fl[c] = fl.get(c, 0) + v[2]
        print("주도섹터(장중) 오늘 수급 반영", len(fl), "종목")
    except (Exception, SystemExit) as e:
        print("주도섹터(장중) 오늘 수급 없음 → 전일까지 기준", e)
    build_lead(bars, ma_days, detail_days, stocks, today, kos_today=kos, fl_today=fl)


def main():
    hm = kst_now().strftime("%H%M")
    if "0800" <= hm < "1100":      # 아침 실행: 개장 전 체크·시초가 점검·아침 업종만 하고 끝
        run_morning()
        try:
            lead_intraday()
        except Exception as e:
            print("주도섹터(장중) 실패", e)
        return
    try:
        fetch_macro()
    except Exception as e:
        print("매크로 실패", e)
    run_flows()


if __name__ == "__main__":
    main()
