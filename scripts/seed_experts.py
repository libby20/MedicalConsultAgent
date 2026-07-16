from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from app.config.settings import settings
from app.models.database import transaction_scope
from app.repositories.expert_repository import ExpertRepository

EXPERTS: list[dict[str, object]] = [
    {
        "name": "张明",
        "hospital": "华东示范三甲医院",
        "department": "神经内科",
        "city": "上海",
        "disease_fields": "阿尔茨海默病,帕金森病,认知障碍",
        "project_experience": "市场研究,专家访谈,诊疗路径研究",
        "years_of_experience": 18,
        "rating": 4.8,
        "availability": True,
    },
    {
        "name": "李华",
        "hospital": "华北示范医学中心",
        "department": "记忆门诊",
        "city": "北京",
        "disease_fields": "阿尔茨海默病,认知障碍",
        "project_experience": "专家访谈,患者旅程研究",
        "years_of_experience": 15,
        "rating": 4.7,
        "availability": True,
    },
    {
        "name": "王磊",
        "hospital": "华南示范医院",
        "department": "神经内科",
        "city": "广州",
        "disease_fields": "阿尔茨海默病,脑血管病",
        "project_experience": "市场准入,市场研究",
        "years_of_experience": 20,
        "rating": 4.6,
        "availability": False,
    },
    {
        "name": "陈静",
        "hospital": "西部示范医院",
        "department": "内分泌科",
        "city": "成都",
        "disease_fields": "糖尿病,肥胖,代谢综合征",
        "project_experience": "市场准入,专家访谈",
        "years_of_experience": 16,
        "rating": 4.9,
        "availability": True,
    },
    {
        "name": "赵强",
        "hospital": "中部示范三甲医院",
        "department": "内分泌科",
        "city": "武汉",
        "disease_fields": "糖尿病,甲状腺疾病",
        "project_experience": "慢病管理研究,市场研究",
        "years_of_experience": 14,
        "rating": 4.5,
        "availability": True,
    },
    {
        "name": "刘敏",
        "hospital": "华东示范肿瘤中心",
        "department": "肿瘤内科",
        "city": "上海",
        "disease_fields": "肺癌,乳腺癌,实体瘤",
        "project_experience": "竞品分析,市场研究,专家访谈",
        "years_of_experience": 19,
        "rating": 4.8,
        "availability": True,
    },
    {
        "name": "周洋",
        "hospital": "华北示范肿瘤医院",
        "department": "肿瘤内科",
        "city": "北京",
        "disease_fields": "肺癌,消化道肿瘤",
        "project_experience": "临床路径研究,竞品分析",
        "years_of_experience": 17,
        "rating": 4.6,
        "availability": True,
    },
    {
        "name": "黄欣",
        "hospital": "华南示范医院",
        "department": "药学部",
        "city": "广州",
        "disease_fields": "糖尿病,肺癌,阿尔茨海默病",
        "project_experience": "市场准入,医保政策研究,医院准入",
        "years_of_experience": 13,
        "rating": 4.4,
        "availability": True,
    },
    {
        "name": "孙悦",
        "hospital": "东部示范医院",
        "department": "医保办",
        "city": "杭州",
        "disease_fields": "慢病,肿瘤,神经系统疾病",
        "project_experience": "市场准入,支付方研究",
        "years_of_experience": 12,
        "rating": 4.3,
        "availability": True,
    },
    {
        "name": "吴涛",
        "hospital": "北方示范医院",
        "department": "神经内科",
        "city": "天津",
        "disease_fields": "帕金森病,阿尔茨海默病",
        "project_experience": "专家访谈,真实世界研究",
        "years_of_experience": 11,
        "rating": 4.2,
        "availability": True,
    },
    {
        "name": "郑琳",
        "hospital": "华中示范医院",
        "department": "呼吸科",
        "city": "长沙",
        "disease_fields": "肺癌,慢阻肺",
        "project_experience": "市场研究,诊疗路径研究",
        "years_of_experience": 13,
        "rating": 4.1,
        "availability": False,
    },
    {
        "name": "冯晨",
        "hospital": "东南示范医院",
        "department": "病理科",
        "city": "南京",
        "disease_fields": "肺癌,分子诊断",
        "project_experience": "竞品分析,检测路径研究",
        "years_of_experience": 15,
        "rating": 4.5,
        "availability": True,
    },
    {
        "name": "马宁",
        "hospital": "西北示范医院",
        "department": "医院管理",
        "city": "西安",
        "disease_fields": "医院准入,药事管理",
        "project_experience": "市场准入,医院流程研究",
        "years_of_experience": 21,
        "rating": 4.4,
        "availability": True,
    },
    {
        "name": "高洁",
        "hospital": "华东示范医院",
        "department": "药学部",
        "city": "上海",
        "disease_fields": "神经系统疾病,肿瘤,慢病",
        "project_experience": "市场准入,医保政策研究",
        "years_of_experience": 16,
        "rating": 4.7,
        "availability": True,
    },
    {
        "name": "林峰",
        "hospital": "南方示范医学中心",
        "department": "内分泌科",
        "city": "深圳",
        "disease_fields": "糖尿病,心血管代谢",
        "project_experience": "市场研究,专家访谈",
        "years_of_experience": 10,
        "rating": 4.0,
        "availability": True,
    },
    {
        "name": "何雨",
        "hospital": "华北示范医院",
        "department": "神经内科",
        "city": "北京",
        "disease_fields": "阿尔茨海默病,认知障碍",
        "project_experience": "竞品分析,专家访谈",
        "years_of_experience": 9,
        "rating": 4.2,
        "availability": True,
    },
    {
        "name": "唐薇",
        "hospital": "西南示范医院",
        "department": "肿瘤内科",
        "city": "重庆",
        "disease_fields": "肺癌,乳腺癌",
        "project_experience": "市场准入,专家访谈",
        "years_of_experience": 18,
        "rating": 4.7,
        "availability": True,
    },
    {
        "name": "蒋博",
        "hospital": "东部示范三甲医院",
        "department": "医保办",
        "city": "南京",
        "disease_fields": "糖尿病,肿瘤,神经系统疾病",
        "project_experience": "医保政策研究,市场准入",
        "years_of_experience": 14,
        "rating": 4.3,
        "availability": False,
    },
    {
        "name": "宋佳",
        "hospital": "华南示范医学中心",
        "department": "记忆门诊",
        "city": "广州",
        "disease_fields": "阿尔茨海默病,老年医学",
        "project_experience": "患者旅程研究,专家访谈",
        "years_of_experience": 12,
        "rating": 4.6,
        "availability": True,
    },
    {
        "name": "邓睿",
        "hospital": "中部示范肿瘤医院",
        "department": "临床研究中心",
        "city": "武汉",
        "disease_fields": "肺癌,临床研究",
        "project_experience": "竞品分析,临床终点研究",
        "years_of_experience": 13,
        "rating": 4.2,
        "availability": True,
    },
]


def seed_experts(replace: bool = False) -> dict[str, int]:
    if replace and settings.is_production:
        raise RuntimeError("Refusing to replace demo expert data in production")

    with transaction_scope() as session:
        repository = ExpertRepository(session)
        if replace:
            replaced = repository.replace_all_demo_experts(EXPERTS)
            return {"inserted": replaced, "updated": 0, "replaced": replaced}
        inserted, updated = repository.upsert_demo_experts(EXPERTS)
        return {"inserted": inserted, "updated": updated, "replaced": 0}


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed simulated expert demo data.")
    parser.add_argument(
        "--replace",
        action="store_true",
        help="Delete existing expert rows and insert demo data. Disabled in production.",
    )
    args = parser.parse_args()
    result = seed_experts(replace=args.replace)
    print(
        "Seeded simulated expert demo data: "
        f"inserted={result['inserted']} updated={result['updated']} replaced={result['replaced']}"
    )


if __name__ == "__main__":
    main()
