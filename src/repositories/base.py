from typing import cast

from beanie import Document, PydanticObjectId
from beanie.odm.queries.update import UpdateResponse


class BaseRepository[ModelType: Document]:
    def __init__(self, model: type[ModelType]):
        self.model = model

    async def get_one(self, **filters) -> ModelType | None:
        return await self.model.find_one(filters)

    async def get_by_id(self, id: PydanticObjectId) -> ModelType | None:
        return await self.model.find_one({"_id": PydanticObjectId(id)})

    async def get_filtered(self, **filters) -> list[ModelType]:
        return await self.model.find(filters).to_list()

    async def get_all(self) -> list[ModelType]:
        return await self.get_filtered()

    async def add(self, data: dict) -> ModelType:
        instance = self.model(**data)
        await instance.insert()
        return instance

    async def delete(self, id: PydanticObjectId) -> None:
        doc = await self.model.get(id)
        if doc:
            await doc.delete()

    async def edit(self, id: PydanticObjectId, data: dict) -> ModelType | None:
        updated_doc = await self.model.find_one({"_id": PydanticObjectId(id)}).update(
            data, response_type=UpdateResponse.NEW_DOCUMENT
        )

        return cast("ModelType | None", updated_doc)
