/* 「토끼와 흑곰」 — 🧲 에즈워즈(ASWAS) 지도 마그넷 출시 지역 · 판매처 데이터 (v73)
   출처:
     · 공식 홈페이지 카탈로그: https://aswas.co.kr/c/korea_map_magnet (65상품 = 지도판·포스터 3 + 지역 마그넷 62)
     · 공식 오프라인 공지: https://m.blog.naver.com/aswas777/222918696585 (UPDATE 2026.10.19)
     · 텀블벅 1~8차 펀딩 (누적 66종 + 자사몰 등록 당진 = 67종)
   v73: 오프라인 매장이 없는 온라인 전용 17개 지역(지도 노출 13곳 포함) + 전 지역 공식 상품 링크.
   제주는 공식 공지에 매장명만 있고 도로명 주소가 없어 hint(위치 힌트)만 둔다.
   이 파일은 데이터만 담는다 — 화면은 app.js 의 🧲 마그넷 출시·매장 탭(v73)이 그린다. */
const MAGNET_STORES = {
 "title": "에즈워즈(ASWAS) 지도 마그넷 출시 지역 · 판매처",
 "updated": "2026.12.22",
 "source": "https://m.blog.naver.com/aswas777/222918696585",
 "sourceNote": "에즈워즈 공식 홈페이지(aswas.co.kr) 지도 마그넷 카탈로그 62종 + 텀블벅 1~8차 66종 + 자사몰 등록 당진(1종) = 67종 · 오프라인 매장 공지 2026.10.19 · 매장별 재고는 방문 전 전화 확인 권장",
 "batch7Note": "7차 신상 8종: 광주 · 군위 · 대구 · 대전 · 동해 · 영천 · 울진 · 통영",
 "areas": [
  "대구·경북",
  "부산·경남",
  "강원",
  "전라·광주",
  "충청·대전",
  "수도권",
  "제주"
 ],
 "regions": [
  {
   "key": "daegu",
   "name": "대구·군위",
   "area": "대구·경북",
   "cityIds": [
    "daegu"
   ],
   "batch7": true,
   "stores": [
    {
     "name": "신기루잡화점",
     "addr": "대구광역시 중구 서성로14길 92"
    }
   ],
   "url": "https://aswas.co.kr/p/%EB%8C%80%EA%B5%AC-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7",
   "urls": [
    {
     "name": "대구",
     "url": "https://aswas.co.kr/p/%EB%8C%80%EA%B5%AC-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7"
    },
    {
     "name": "군위",
     "url": "https://aswas.co.kr/p/%EA%B5%B0%EC%9C%84-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7"
    }
   ]
  },
  {
   "key": "gyeongju",
   "name": "경주",
   "area": "대구·경북",
   "cityIds": [
    "gyeongju"
   ],
   "batch7": false,
   "stores": [
    {
     "name": "히피몬드 호코리점",
     "addr": "경상북도 경주시 포석로 1065 1층"
    },
    {
     "name": "대릉원 예술창고",
     "addr": "경상북도 경주시 포석로1068번길 27-1"
    },
    {
     "name": "교동실크로드 카페&공방",
     "addr": "경상북도 경주시 교촌길 39-13"
    },
    {
     "name": "불국사 미술관",
     "addr": "경상북도 경주시 진현동 산16-3"
    },
    {
     "name": "미묘한",
     "addr": "경상북도 경주시 쪽샘길 6"
    },
    {
     "name": "베어58",
     "addr": "경상북도 경주시 포석로 1058-7 58호"
    },
    {
     "name": "오홀리데이",
     "addr": "경상북도 경주시 포석로 1061"
    },
    {
     "name": "하우해브유빈",
     "addr": "경상북도 경주시 포석로1068번길 15"
    },
    {
     "name": "하우해브유빈 플래그십스토어",
     "addr": "경상북도 경주시 포석로1068번길 17"
    }
   ],
   "url": "https://aswas.co.kr/p/%EA%B2%BD%EC%A3%BC-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7"
  },
  {
   "key": "mungyeong",
   "name": "문경",
   "area": "대구·경북",
   "cityIds": [
    "mungyeong"
   ],
   "batch7": false,
   "stores": [
    {
     "name": "문경오미자테마터널",
     "addr": "경상북도 문경시 마성면 문경대로 1356-1"
    },
    {
     "name": "문경시 농특산물직판장",
     "addr": "경상북도 문경시 문경읍 새재로 935"
    }
   ],
   "url": "https://aswas.co.kr/p/%EB%AC%B8%EA%B2%BD-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7"
  },
  {
   "key": "ulleung",
   "name": "울릉·독도",
   "area": "대구·경북",
   "cityIds": [],
   "batch7": false,
   "stores": [
    {
     "name": "독도문방구",
     "addr": "경상북도 울릉군 울릉읍 울릉순환로 164-4 1층"
    }
   ],
   "url": "https://aswas.co.kr/p/%EC%9A%B8%EB%A6%89%EB%8F%84-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7",
   "urls": [
    {
     "name": "울릉도",
     "url": "https://aswas.co.kr/p/%EC%9A%B8%EB%A6%89%EB%8F%84-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7"
    },
    {
     "name": "독도",
     "url": "https://aswas.co.kr/p/%EB%8F%85%EB%8F%84-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7"
    }
   ]
  },
  {
   "key": "andong",
   "name": "안동",
   "area": "대구·경북",
   "cityIds": [
    "andong"
   ],
   "batch7": false,
   "stores": [
    {
     "name": "까치구멍집 선물보자기",
     "addr": "경상북도 안동시 석주로 203"
    },
    {
     "name": "하회상회",
     "addr": "경상북도 안동시 풍천면 전서로 214-6"
    },
    {
     "name": "월영매점",
     "addr": "경상북도 안동시 민속촌길 23"
    }
   ],
   "url": "https://aswas.co.kr/p/%EC%95%88%EB%8F%99-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7"
  },
  {
   "key": "pohang",
   "name": "포항",
   "area": "대구·경북",
   "cityIds": [
    "pohang"
   ],
   "batch7": false,
   "stores": [
    {
     "name": "땡스얼랏 포항",
     "addr": "경상북도 포항시 북구 환호공원길 13"
    },
    {
     "name": "아로마오브헤븐",
     "addr": "경상북도 포항시 남구 구룡포읍 구룡포길 128"
    },
    {
     "name": "하늘향기",
     "addr": "경상북도 포항시 남구 구룡포읍 구룡포길 123-2"
    },
    {
     "name": "까멜리아",
     "addr": "경상북도 포항시 남구 구룡포읍 구룡포길 135-1"
    }
   ],
   "url": "https://aswas.co.kr/p/%ED%8F%AC%ED%95%AD-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7"
  },
  {
   "key": "yeongdeok",
   "name": "영덕",
   "area": "대구·경북",
   "cityIds": [
    "yeongdeok"
   ],
   "batch7": false,
   "stores": [
    {
     "name": "강구항소품샵",
     "addr": "경상북도 영덕군 강구면 강구대게2길 8"
    }
   ],
   "url": "https://aswas.co.kr/p/%EC%98%81%EB%8D%95-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7"
  },
  {
   "key": "yeongcheon",
   "name": "영천",
   "area": "대구·경북",
   "cityIds": [],
   "batch7": true,
   "stores": [
    {
     "name": "와이공작소",
     "addr": "경상북도 영천시 백신애길 2"
    }
   ],
   "url": "https://aswas.co.kr/p/%EC%98%81%EC%B2%9C-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7"
  },
  {
   "key": "uljin",
   "name": "울진",
   "area": "대구·경북",
   "cityIds": [
    "uljin"
   ],
   "batch7": true,
   "stores": [
    {
     "name": "서점 오브덕",
     "addr": "경상북도 울진군 울진읍 읍내8길 5 5층"
    }
   ],
   "url": "https://aswas.co.kr/p/%EC%9A%B8%EC%A7%84-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7"
  },
  {
   "key": "busan",
   "name": "부산",
   "area": "부산·경남",
   "cityIds": [
    "busan"
   ],
   "batch7": false,
   "stores": [
    {
     "name": "부산엑스더스카이",
     "addr": "부산광역시 해운대구 달맞이길 30"
    },
    {
     "name": "히피몬드 해리단길점",
     "addr": "부산광역시 해운대구 우동1로38번가길 1 중앙동 102호"
    },
    {
     "name": "아기자기체험장",
     "addr": "부산광역시 사하구 감내2로 182"
    },
    {
     "name": "다 새김",
     "addr": "부산광역시 사하구 감내2로 200"
    },
    {
     "name": "블루스텝",
     "addr": "부산광역시 해운대구 청사포로 116"
    },
    {
     "name": "해운대블루라인파크 미포정거장",
     "addr": "부산광역시 해운대구 달맞이길62번길 13"
    },
    {
     "name": "해동상회",
     "addr": "부산광역시 기장군 기장읍 용궁길 62-9 1층"
    },
    {
     "name": "클램샌드 부산",
     "addr": "부산광역시 해운대구 청사포로 120-1 1층"
    },
    {
     "name": "작은별"
    }
   ],
   "url": "https://aswas.co.kr/p/%EB%B6%80%EC%82%B0-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7"
  },
  {
   "key": "geoje",
   "name": "거제",
   "area": "부산·경남",
   "cityIds": [
    "geoje"
   ],
   "batch7": false,
   "stores": [
    {
     "name": "몽돌상점",
     "addr": "경상남도 거제시 장목면 복항길 22"
    },
    {
     "name": "성포문방구",
     "addr": "경상남도 거제시 성포로3길 1"
    }
   ],
   "url": "https://aswas.co.kr/p/%EA%B1%B0%EC%A0%9C-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7"
  },
  {
   "key": "namhae",
   "name": "남해",
   "area": "부산·경남",
   "cityIds": [
    "namhae"
   ],
   "batch7": false,
   "stores": [
    {
     "name": "초록스토어",
     "addr": "경상남도 남해군 삼동면 동부대로1876번길 38"
    },
    {
     "name": "오시다남해",
     "addr": "경상남도 남해군 남면 남면로679번길 14"
    }
   ],
   "url": "https://aswas.co.kr/p/%EB%82%A8%ED%95%B4-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7"
  },
  {
   "key": "jinju",
   "name": "진주",
   "area": "부산·경남",
   "cityIds": [
    "jinju"
   ],
   "batch7": false,
   "stores": [
    {
     "name": "배건네공작소",
     "addr": "경상남도 진주시 강남로325번길 7-1 1층"
    }
   ],
   "url": "https://aswas.co.kr/p/%EC%A7%84%EC%A3%BC-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7"
  },
  {
   "key": "tongyeong",
   "name": "통영",
   "area": "부산·경남",
   "cityIds": [
    "tongyeong"
   ],
   "batch7": true,
   "stores": [
    {
     "name": "어거스트램",
     "addr": "경상남도 통영시 통새미길 18 1층"
    },
    {
     "name": "동피랑그림가게 그러나",
     "addr": "경상남도 통영시 동피랑2길 30"
    }
   ],
   "url": "https://aswas.co.kr/p/%ED%86%B5%EC%98%81-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7"
  },
  {
   "key": "ulsan",
   "name": "울산",
   "area": "부산·경남",
   "cityIds": [
    "ulsan"
   ],
   "batch7": false,
   "onlineOnly": true,
   "batch": "5차",
   "stores": [],
   "url": "https://aswas.co.kr/p/%EC%9A%B8%EC%82%B0-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7"
  },
  {
   "key": "changwon",
   "name": "창원",
   "area": "부산·경남",
   "cityIds": [
    "changwon"
   ],
   "batch7": false,
   "onlineOnly": true,
   "batch": "4차",
   "stores": [],
   "url": "https://aswas.co.kr/p/%EC%B0%BD%EC%9B%90-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7"
  },
  {
   "key": "sokcho",
   "name": "속초",
   "area": "강원",
   "cityIds": [
    "sokcho"
   ],
   "batch7": false,
   "stores": [
    {
     "name": "속양고",
     "addr": "강원특별자치도 속초시 대포항길 186 지하1층"
    },
    {
     "name": "속양고 기념품가게·속속드리",
     "addr": "강원특별자치도 속초시 수복로 195-1 2층"
    },
    {
     "name": "신기루상점",
     "addr": "강원특별자치도 속초시 중앙로129번길 6"
    },
    {
     "name": "대포항선물가게",
     "addr": "강원특별자치도 속초시 대포항길 30 1층"
    },
    {
     "name": "청호로 90",
     "addr": "강원특별자치도 속초시 청호로 90"
    },
    {
     "name": "과자의성",
     "addr": "강원특별자치도 속초시 미시령로 3010"
    },
    {
     "name": "디글디글 속초 조양점",
     "addr": "강원특별자치도 속초시 선사로5길 21 1층~2층"
    },
    {
     "name": "디글디글 속초 교동점",
     "addr": "강원특별자치도 속초시 배움터길 4 1층"
    },
    {
     "name": "디글디글 속초 호텔점",
     "addr": "강원특별자치도 속초시 중앙로 149"
    }
   ],
   "url": "https://aswas.co.kr/p/%EC%86%8D%EC%B4%88-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7"
  },
  {
   "key": "gangneung",
   "name": "강릉",
   "area": "강원",
   "cityIds": [
    "gangneung"
   ],
   "batch7": false,
   "stores": [
    {
     "name": "라미상점",
     "addr": "강원특별자치도 강릉시 강릉대로 186 2층"
    },
    {
     "name": "유라유라",
     "addr": "강원특별자치도 강릉시 임영로 187 2층"
    },
    {
     "name": "월화선물가게",
     "addr": "강원특별자치도 강릉시 금성로11번길 11"
    },
    {
     "name": "유리알유희 소품샵",
     "addr": "강원특별자치도 강릉시 창해로 351-2"
    },
    {
     "name": "라라의안목",
     "addr": "강원특별자치도 강릉시 창해로 6"
    },
    {
     "name": "안목역 선물상점",
     "addr": "강원특별자치도 강릉시 창해로2번길 2"
    },
    {
     "name": "잇츠안목",
     "addr": "강원특별자치도 강릉시 창해로2번길 4"
    }
   ],
   "url": "https://aswas.co.kr/p/%EA%B0%95%EB%A6%89-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7"
  },
  {
   "key": "yeongwol",
   "name": "영월",
   "area": "강원",
   "cityIds": [
    "yeongwol"
   ],
   "batch7": false,
   "stores": [
    {
     "name": "영월동굴생태관",
     "addr": "강원특별자치도 영월군 김삿갓면 영월동로 1121-15"
    }
   ],
   "url": "https://aswas.co.kr/p/%EC%98%81%EC%9B%94-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7"
  },
  {
   "key": "pyeongchang",
   "name": "평창",
   "area": "강원",
   "cityIds": [
    "pyeongchang"
   ],
   "batch7": false,
   "stores": [
    {
     "name": "대관령양떼목장",
     "addr": "강원특별자치도 평창군 대관령면 대관령마루길 483-32"
    },
    {
     "name": "가가화화",
     "addr": "강원특별자치도 평창군 봉평면 기풍5길 25 1층 105호"
    },
    {
     "name": "대관령 하늘목장",
     "addr": "강원특별자치도 평창군 대관령면 횡계리 470-5"
    }
   ],
   "url": "https://aswas.co.kr/p/%ED%8F%89%EC%B0%BD-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7"
  },
  {
   "key": "yangyang",
   "name": "양양",
   "area": "강원",
   "cityIds": [
    "yangyang"
   ],
   "batch7": false,
   "stores": [
    {
     "name": "양양상점",
     "addr": "강원특별자치도 양양군 양양읍 남문6길 8-1 1층"
    },
    {
     "name": "토리앤굿즈",
     "addr": "강원특별자치도 양양군 양양읍 남문5길 9 가동 41호"
    },
    {
     "name": "야양와짜니",
     "addr": "강원특별자치도 양양군 강현면 해맞이길 46"
    }
   ],
   "url": "https://aswas.co.kr/p/%EC%96%91%EC%96%91-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7"
  },
  {
   "key": "jeongseon",
   "name": "정선",
   "area": "강원",
   "cityIds": [
    "jeongseon"
   ],
   "batch7": false,
   "stores": [
    {
     "name": "다희마켓",
     "addr": "강원특별자치도 정선군 사북읍 사북2길 10 사북시장 청년몰 103호"
    }
   ],
   "url": "https://aswas.co.kr/p/%EC%A0%95%EC%84%A0-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7"
  },
  {
   "key": "donghae",
   "name": "동해",
   "area": "강원",
   "cityIds": [
    "donghae"
   ],
   "batch7": true,
   "stores": [
    {
     "name": "무코야 선물가게",
     "addr": "강원특별자치도 동해시 등대오름길 24-5"
    },
    {
     "name": "고래",
     "addr": "강원특별자치도 동해시 일출로 7"
    }
   ],
   "url": "https://aswas.co.kr/p/%EB%8F%99%ED%95%B4-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7"
  },
  {
   "key": "chuncheon",
   "name": "춘천",
   "area": "강원",
   "cityIds": [
    "chuncheon"
   ],
   "batch7": false,
   "stores": [
    {
     "name": "붓이야기박물관",
     "addr": "강원특별자치도 춘천시 서면 박사로 906"
    },
    {
     "name": "강원도향토공예관",
     "addr": "강원특별자치도 춘천시 춘천로 19"
    }
   ],
   "batch8": true,
   "url": "https://aswas.co.kr/p/%EC%B6%98%EC%B2%9C-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7"
  },
  {
   "key": "goseong_gw",
   "name": "고성",
   "area": "강원",
   "cityIds": [
    "goseong_gw"
   ],
   "batch7": false,
   "onlineOnly": true,
   "batch": "5차",
   "stores": [],
   "url": "https://aswas.co.kr/p/%EA%B3%A0%EC%84%B1-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7"
  },
  {
   "key": "inje",
   "name": "인제",
   "area": "강원",
   "cityIds": [
    "inje"
   ],
   "batch7": false,
   "onlineOnly": true,
   "batch": "4차",
   "stores": [],
   "url": "https://aswas.co.kr/p/%EC%9D%B8%EC%A0%9C-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7"
  },
  {
   "key": "jeonju",
   "name": "전주",
   "area": "전라·광주",
   "cityIds": [
    "jeonju"
   ],
   "batch7": false,
   "stores": [
    {
     "name": "소풍",
     "addr": "전북특별자치도 전주시 완산구 경기전길 151 (교동)"
    },
    {
     "name": "아기자기빌리지",
     "addr": "전북특별자치도 전주시 완산구 태조로 35"
    },
    {
     "name": "작은별",
     "addr": "전북특별자치도 전주시 완산구 한지길 84"
    }
   ],
   "url": "https://aswas.co.kr/p/%EC%A0%84%EC%A3%BC-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7"
  },
  {
   "key": "namwon",
   "name": "남원",
   "area": "전라·광주",
   "cityIds": [
    "namwon"
   ],
   "batch7": false,
   "stores": [
    {
     "name": "추냔이네",
     "addr": "전북특별자치도 남원시 하정2길 13-6"
    },
    {
     "name": "루원소품샵",
     "addr": "전북특별자치도 남원시 광한서로 41-1 1층"
    }
   ],
   "url": "https://aswas.co.kr/p/%EB%82%A8%EC%9B%90-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7"
  },
  {
   "key": "gunsan",
   "name": "군산",
   "area": "전라·광주",
   "cityIds": [
    "gunsan"
   ],
   "batch7": false,
   "stores": [
    {
     "name": "아토마켓 군산점",
     "addr": "전북특별자치도 군산시 구영6길 85"
    }
   ],
   "batch8": true
  },
  {
   "key": "gwangju",
   "name": "광주",
   "area": "전라·광주",
   "cityIds": [
    "gwangju"
   ],
   "batch7": true,
   "stores": [
    {
     "name": "광주우수공예품전시판매장 (금남지하상가)",
     "addr": "광주광역시 동구 서석로 56 금남로지하상가"
    },
    {
     "name": "파파샵",
     "addr": "광주광역시 동구 장동로 2 1층"
    }
   ],
   "url": "https://aswas.co.kr/p/%EA%B4%91%EC%A3%BC-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7"
  },
  {
   "key": "yeosu",
   "name": "여수",
   "area": "전라·광주",
   "cityIds": [
    "yeosu"
   ],
   "batch7": false,
   "stores": [
    {
     "name": "올굿띵스",
     "addr": "전라남도 여수시 중앙로 66-1 2층"
    },
    {
     "name": "아쿠아플라넷 여수",
     "addr": "전라남도 여수시 오동도로 61-11"
    },
    {
     "name": "라마다프라자 여수",
     "addr": "전라남도 여수시 돌산읍 강남로 11"
    }
   ],
   "url": "https://aswas.co.kr/p/%EC%97%AC%EC%88%98-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7"
  },
  {
   "key": "gurye",
   "name": "구례",
   "area": "전라·광주",
   "cityIds": [
    "gurye"
   ],
   "batch7": false,
   "stores": [
    {
     "name": "텃밭 카페와소품",
     "addr": "전라남도 구례군 구례읍 봉성로 55 1층"
    }
   ],
   "url": "https://aswas.co.kr/p/%EA%B5%AC%EB%A1%80-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7"
  },
  {
   "key": "goheung",
   "name": "고흥",
   "area": "전라·광주",
   "cityIds": [
    "goheung"
   ],
   "batch7": false,
   "stores": [
    {
     "name": "고흥 만남의광장",
     "addr": "전라남도 고흥군 동강면 고흥로 4797"
    }
   ],
   "url": "https://aswas.co.kr/p/%EA%B3%A0%ED%9D%A5-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7"
  },
  {
   "key": "jindo",
   "name": "진도",
   "area": "전라·광주",
   "cityIds": [
    "jindo"
   ],
   "batch7": false,
   "stores": [
    {
     "name": "남도전통미술관",
     "addr": "전라남도 진도군 의신면 운림산방로 315"
    },
    {
     "name": "파도 경양&분식",
     "addr": "전남광주통합특별시 진도군 군내면 만금길 112-41 전망대 5,6층"
    }
   ],
   "url": "https://aswas.co.kr/p/%EC%A7%84%EB%8F%84-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7"
  },
  {
   "key": "wando",
   "name": "완도",
   "area": "전라·광주",
   "cityIds": [
    "wando"
   ],
   "batch7": false,
   "stores": [
    {
     "name": "완도네시아",
     "addr": "전라남도 완도군 완도읍 장보고대로 262"
    }
   ],
   "url": "https://aswas.co.kr/p/%EC%99%84%EB%8F%84-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7"
  },
  {
   "key": "mokpo",
   "name": "목포",
   "area": "전라·광주",
   "cityIds": [
    "mokpo"
   ],
   "batch7": false,
   "onlineOnly": true,
   "batch": "6차",
   "stores": [],
   "url": "https://aswas.co.kr/p/%EB%AA%A9%ED%8F%AC-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7"
  },
  {
   "key": "boseong",
   "name": "보성",
   "area": "전라·광주",
   "cityIds": [
    "boseong"
   ],
   "batch7": false,
   "batch8": true,
   "onlineOnly": true,
   "batch": "8차",
   "stores": [],
   "url": "https://aswas.co.kr/p/admin-muq8msh0-item"
  },
  {
   "key": "haenam",
   "name": "해남",
   "area": "전라·광주",
   "cityIds": [
    "haenam"
   ],
   "batch7": false,
   "batch8": true,
   "onlineOnly": true,
   "batch": "8차",
   "stores": []
  },
  {
   "key": "gochang",
   "name": "고창",
   "area": "전라·광주",
   "cityIds": [],
   "batch7": false,
   "onlineOnly": true,
   "batch": "6차",
   "stores": [],
   "url": "https://aswas.co.kr/p/%EA%B3%A0%EC%B0%BD-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7"
  },
  {
   "key": "hwasun",
   "name": "화순",
   "area": "전라·광주",
   "cityIds": [],
   "batch7": false,
   "onlineOnly": true,
   "batch": "2차",
   "stores": [],
   "url": "https://aswas.co.kr/p/%ED%99%94%EC%88%9C-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7"
  },
  {
   "key": "daejeon",
   "name": "대전",
   "area": "충청·대전",
   "cityIds": [
    "daejeon"
   ],
   "batch7": true,
   "stores": [
    {
     "name": "아이쿠딩 (롯데백화점 대전점 1층)",
     "addr": "대전광역시 서구 계룡로 598 롯데백화점대전점"
    }
   ],
   "url": "https://aswas.co.kr/p/%EB%8C%80%EC%A0%84-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7"
  },
  {
   "key": "chungju",
   "name": "충주",
   "area": "충청·대전",
   "cityIds": [
    "chungju"
   ],
   "batch7": false,
   "stores": [
    {
     "name": "활옥동굴 기프트숍",
     "addr": "충청북도 충주시 목벌동 322-2"
    },
    {
     "name": "관아골 하이라이트 by Forestroom",
     "addr": "충청북도 충주시 관아1길 20 1층"
    }
   ],
   "url": "https://aswas.co.kr/p/%EC%B6%A9%EC%A3%BC-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7"
  },
  {
   "key": "danyang",
   "name": "단양",
   "area": "충청·대전",
   "cityIds": [
    "danyang"
   ],
   "batch7": false,
   "stores": [
    {
     "name": "삼봉이네",
     "addr": "충청북도 단양군 단양읍 수변로 69 1층"
    },
    {
     "name": "삼봉이네",
     "addr": "충청북도 단양군 매포읍 삼봉로 644-13 도담삼봉휴게소 1층"
    },
    {
     "name": "단양노트",
     "addr": "충청북도 단양군 단양읍 도전4길 22-1"
    }
   ],
   "url": "https://aswas.co.kr/p/%EB%8B%A8%EC%96%91-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7"
  },
  {
   "key": "jecheon",
   "name": "제천",
   "area": "충청·대전",
   "cityIds": [
    "jecheon"
   ],
   "batch7": false,
   "stores": [
    {
     "name": "눈바래다",
     "addr": "충청북도 제천시 의림대로16길 10 (중앙로2가)"
    }
   ],
   "url": "https://aswas.co.kr/p/%EC%A0%9C%EC%B2%9C-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7"
  },
  {
   "key": "gongju",
   "name": "공주",
   "area": "충청·대전",
   "cityIds": [
    "gongju"
   ],
   "batch7": false,
   "stores": [
    {
     "name": "하솜공방 & 고마스토리 무인샵",
     "addr": "충청남도 공주시 감영길 19 1층"
    }
   ],
   "url": "https://aswas.co.kr/p/%EA%B3%B5%EC%A3%BC-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7"
  },
  {
   "key": "taean",
   "name": "태안",
   "area": "충청·대전",
   "cityIds": [
    "taean"
   ],
   "batch7": false,
   "stores": [
    {
     "name": "서담상회",
     "addr": "충청남도 태안군 안면읍 안면대로 2703 1층"
    },
    {
     "name": "더노블세비지",
     "addr": "충청남도 태안군 안면읍 장터로 104 2층 40호"
    }
   ],
   "url": "https://aswas.co.kr/p/%ED%83%9C%EC%95%88-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7"
  },
  {
   "key": "yesan",
   "name": "예산",
   "area": "충청·대전",
   "cityIds": [],
   "batch7": false,
   "stores": [
    {
     "name": "꼼지락 이야기",
     "addr": "충청남도 예산군 예산읍 예산로194번길 24 1층 101호"
    },
    {
     "name": "예산시장 (덕산상회)",
     "addr": "충청남도 예산군 예산읍 예산시장길 2"
    }
   ],
   "url": "https://aswas.co.kr/p/%EC%98%88%EC%82%B0-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7"
  },
  {
   "key": "cheongju",
   "name": "청주",
   "area": "충청·대전",
   "cityIds": [
    "cheongju"
   ],
   "batch7": false,
   "batch8": true,
   "onlineOnly": true,
   "batch": "8차",
   "stores": [],
   "url": "https://aswas.co.kr/p/%EC%B2%AD%EC%A3%BC-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7"
  },
  {
   "key": "buyeo",
   "name": "부여",
   "area": "충청·대전",
   "cityIds": [
    "buyeo"
   ],
   "batch7": false,
   "batch8": true,
   "onlineOnly": true,
   "batch": "8차",
   "stores": []
  },
  {
   "key": "dangjin",
   "name": "당진",
   "area": "충청·대전",
   "cityIds": [
    "dangjin"
   ],
   "batch7": false,
   "onlineOnly": true,
   "batch": "사이트",
   "stores": [],
   "url": "https://aswas.co.kr/p/admin-mw1qwa0m-item"
  },
  {
   "key": "hongseong",
   "name": "홍성",
   "area": "충청·대전",
   "cityIds": [],
   "batch7": false,
   "onlineOnly": true,
   "batch": "6차",
   "stores": [],
   "url": "https://aswas.co.kr/p/%ED%99%8D%EC%84%B1-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7"
  },
  {
   "key": "seoul",
   "name": "서울",
   "area": "수도권",
   "cityIds": [
    "seoul"
   ],
   "batch7": false,
   "stores": [
    {
     "name": "남산 N서울타워 N기프트",
     "addr": "서울특별시 용산구 남산공원길 105"
    },
    {
     "name": "롯데월드 아쿠아리움 기념품숍",
     "addr": "서울특별시 송파구 올림픽로 300 롯데월드몰 B1"
    }
   ],
   "url": "https://aswas.co.kr/p/%EC%84%9C%EC%9A%B8-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7"
  },
  {
   "key": "incheon",
   "name": "인천",
   "area": "수도권",
   "cityIds": [
    "incheon"
   ],
   "batch7": false,
   "stores": [
    {
     "name": "인천국제공항 제2여객터미널 북앤스토어",
     "addr": "인천광역시 중구 제2터미널대로 446"
    },
    {
     "name": "팔팔에스티",
     "addr": "인천광역시 중구 차이나타운로 11-2"
    },
    {
     "name": "우물옆그집",
     "addr": "인천광역시 제물포구 동화마을길 49 1층"
    }
   ],
   "url": "https://aswas.co.kr/p/%EC%9D%B8%EC%B2%9C-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7"
  },
  {
   "key": "ganghwa",
   "name": "강화",
   "area": "수도권",
   "cityIds": [
    "ganghwa"
   ],
   "batch7": false,
   "stores": [
    {
     "name": "마켓섬강화",
     "addr": "인천광역시 강화군 강화읍 신문길18번길 15"
    }
   ],
   "url": "https://aswas.co.kr/p/%EA%B0%95%ED%99%94-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7"
  },
  {
   "key": "suwon",
   "name": "수원",
   "area": "수도권",
   "cityIds": [
    "suwon"
   ],
   "batch7": false,
   "stores": [
    {
     "name": "달빛행궁 장안문점",
     "addr": "경기도 수원시 팔달구 정조로 893 B동 102호"
    },
    {
     "name": "달빛행궁",
     "addr": "경기도 수원시 팔달구 화서문로45번길 2 1층"
    },
    {
     "name": "아쿠아플라넷 광교",
     "addr": "경기도 수원시 영통구 광교중앙로 124 갤러리아 광교 파사쥬 지하 1층"
    }
   ],
   "url": "https://aswas.co.kr/p/%EC%88%98%EC%9B%90-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7"
  },
  {
   "key": "goyang",
   "name": "고양",
   "area": "수도권",
   "cityIds": [],
   "batch7": false,
   "stores": [
    {
     "name": "아쿠아플라넷 일산",
     "addr": "경기도 고양시 일산서구 한류월드로 282"
    }
   ],
   "url": "https://aswas.co.kr/p/%EA%B3%A0%EC%96%91-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7"
  },
  {
   "key": "yongin",
   "name": "용인",
   "area": "수도권",
   "cityIds": [
    "yongin"
   ],
   "batch7": false,
   "stores": [
    {
     "name": "한국민속촌",
     "addr": "경기도 용인시 기흥구 민속촌로 90"
    }
   ],
   "url": "https://aswas.co.kr/p/%EC%9A%A9%EC%9D%B8-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7"
  },
  {
   "key": "yeoju",
   "name": "여주",
   "area": "수도권",
   "cityIds": [],
   "batch7": false,
   "stores": [
    {
     "name": "씽씽스튜디오",
     "addr": "경기도 여주시 청심로132번길 7 103호"
    }
   ],
   "batch8": true
  },
  {
   "key": "pocheon",
   "name": "포천",
   "area": "수도권",
   "cityIds": [
    "pocheon"
   ],
   "batch7": false,
   "stores": [
    {
     "name": "지오샵",
     "addr": "경기도 포천시 영북면 비둘기낭길 161"
    }
   ],
   "batch8": true
  },
  {
   "key": "gapyeong",
   "name": "가평",
   "area": "수도권",
   "cityIds": [
    "gapyeong"
   ],
   "batch7": false,
   "onlineOnly": true,
   "batch": "5차",
   "stores": [],
   "url": "https://aswas.co.kr/p/%EA%B0%80%ED%8F%89-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7"
  },
  {
   "key": "paju",
   "name": "파주",
   "area": "수도권",
   "cityIds": [
    "paju"
   ],
   "batch7": false,
   "onlineOnly": true,
   "batch": "6차",
   "stores": [],
   "url": "https://aswas.co.kr/p/%ED%8C%8C%EC%A3%BC-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7"
  },
  {
   "key": "hwaseong",
   "name": "화성",
   "area": "수도권",
   "cityIds": [
    "hwaseong"
   ],
   "batch7": false,
   "onlineOnly": true,
   "batch": "5차",
   "stores": [],
   "url": "https://aswas.co.kr/p/%ED%99%94%EC%84%B1-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7"
  },
  {
   "key": "gimpo",
   "name": "김포",
   "area": "수도권",
   "cityIds": [],
   "batch7": false,
   "onlineOnly": true,
   "batch": "3차",
   "stores": [],
   "url": "https://aswas.co.kr/p/%EA%B9%80%ED%8F%AC-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7"
  },
  {
   "key": "jeju",
   "name": "제주",
   "area": "제주",
   "cityIds": [
    "jeju",
    "seogwipo"
   ],
   "batch7": false,
   "stores": [
    {
     "name": "안녕성산"
    },
    {
     "name": "아쿠아플라넷"
    },
    {
     "name": "블루베이"
    },
    {
     "name": "블링제주",
     "hint": "동문로 4 신협상가 2호"
    },
    {
     "name": "하이제주"
    },
    {
     "name": "제주신화월드"
    },
    {
     "name": "카멜리아힐"
    },
    {
     "name": "들령가게",
     "hint": "올레시장"
    },
    {
     "name": "헬로우제주",
     "hint": "월정 & 함덕"
    },
    {
     "name": "화목원"
    },
    {
     "name": "마트로",
     "hint": "탑동점"
    },
    {
     "name": "한국기념품백화점"
    },
    {
     "name": "선물가게바나나",
     "hint": "서귀포 & 공항점"
    },
    {
     "name": "오달콤",
     "hint": "함덕 & 협재"
    },
    {
     "name": "덕산"
    },
    {
     "name": "한담몰"
    },
    {
     "name": "아꼬미"
    },
    {
     "name": "제주규리"
    },
    {
     "name": "기억해제주"
    },
    {
     "name": "제주고래"
    },
    {
     "name": "중정로73",
     "hint": "올레시장"
    },
    {
     "name": "곶자왈카페"
    },
    {
     "name": "바이제주"
    },
    {
     "name": "사계절제주"
    },
    {
     "name": "세잎클로버"
    },
    {
     "name": "대포마을회"
    },
    {
     "name": "제주소품"
    },
    {
     "name": "에이치인제주"
    },
    {
     "name": "웨이뷰"
    },
    {
     "name": "선물고팡 함덕점"
    },
    {
     "name": "조랑말을탄돈키호테공항점"
    },
    {
     "name": "올레파머스월정"
    },
    {
     "name": "해녀커피"
    },
    {
     "name": "오달콤제주"
    },
    {
     "name": "펠롱잡화점"
    },
    {
     "name": "웰컴제주"
    },
    {
     "name": "88스토어"
    },
    {
     "name": "제스토리"
    }
   ],
   "url": "https://aswas.co.kr/p/%EC%A0%9C%EC%A3%BC-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7",
   "urls": [
    {
     "name": "제주",
     "url": "https://aswas.co.kr/p/%EC%A0%9C%EC%A3%BC-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7"
    },
    {
     "name": "서귀포",
     "url": "https://aswas.co.kr/p/%EC%84%9C%EA%B7%80%ED%8F%AC-%EC%A7%80%EB%8F%84%EB%A7%88%EA%B7%B8%EB%84%B7"
    }
   ]
  }
 ],
 "onlineUrl": "https://smartstore.naver.com/aswas",
 "batch8Note": "8차 신상 8종: 군산 · 보성 · 부여 · 여주 · 청주 · 춘천 · 포천 · 해남",
 "catalogUrl": "https://aswas.co.kr/c/korea_map_magnet",
 "tumblbug8Url": "https://tumblbug.com/mapmagnet8",
 "totalProducts": 67
};

/* 전역 노출 (classic script) */
window.MAGNET_STORES = MAGNET_STORES;
