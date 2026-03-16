import asyncio, sys, shutil, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app.core.database import AsyncSessionLocal
from app.models import knowledge
from sqlalchemy import delete

async def reset():
    async with AsyncSessionLocal() as s:
        await s.execute(delete(knowledge.KnowledgeDocument))
        await s.execute(delete(knowledge.KnowledgeBase))
        await s.commit()
    vdir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'vector_store')
    if os.path.exists(vdir):
        shutil.rmtree(vdir)
        print(f"已删除向量存储目录: {vdir}")
    print("重置完成！")

asyncio.run(reset())
