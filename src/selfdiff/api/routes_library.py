import asyncio
from pathlib import Path
from fastapi import APIRouter, Request
from pydantic import Field
from selfdiff.models import StrictModel
from selfdiff.errors import AppError
from selfdiff.sources.ingest import preview_upload, preview_path, MAX_FILE

router = APIRouter(prefix='/api')


class WorkspaceBody(StrictModel):
    name: str = Field(min_length=1, max_length=120)


class WorkspaceRef(StrictModel):
    workspace_id: str


class PathBody(WorkspaceRef):
    source: str
    path: str = Field(max_length=4096)


@router.get('/workspaces')
def workspaces(request: Request):
    return request.app.state.repo.workspaces()


@router.post('/workspaces')
def new_workspace(request: Request, body: WorkspaceBody):
    return request.app.state.repo.create_workspace(body.name)


@router.post('/demo')
def new_demo(request: Request):
    from selfdiff.demo import create_demo_workspace
    return {'id': create_demo_workspace(request.app.state.repo)}


def remember(request, wid, preview, generation):
    state = request.app.state
    summary = preview.public()
    with state.repo.preview_lock:
        if state.repo.preview_generations.get(wid, 0) != generation:
            raise AppError('preview', '预览期间删除了会话，请重新选择资料。', 409)
        if len(state.previews) >= 3:
            del state.previews[next(iter(state.previews))]
        state.previews[preview.preview_id] = (wid, preview)
    return summary


def start_preview(request, wid):
    repo = request.app.state.repo
    with repo.preview_lock:
        generation = repo.preview_generations.get(wid, 0)
    if repo.workspace(wid)['demo']:
        raise AppError('demo_isolation', '示例空间不接收个人资料，请返回开始页选择“导入我的会话”。', 409)
    return generation


@router.post('/imports/preview')
async def upload(request: Request, workspace_id: str, source: str, filename: str):
    generation = await asyncio.to_thread(start_preview, request, workspace_id)
    data = bytearray()
    async for part in request.stream():
        data.extend(part)
        if len(data) > MAX_FILE:
            raise AppError('limit', '单文件超过 50 MiB。', 413)
    preview = await asyncio.to_thread(preview_upload, source, Path(filename).name, bytes(data))
    return await asyncio.to_thread(remember, request, workspace_id, preview, generation)


@router.post('/imports/path-preview')
def path_import(request: Request, body: PathBody):
    generation = start_preview(request, body.workspace_id)
    preview = preview_path(body.source, Path(body.path))
    return remember(request, body.workspace_id, preview, generation)


@router.post('/imports/{preview_id}/confirm')
def confirm(request: Request, preview_id: str, body: WorkspaceRef):
    state = request.app.state
    # A preview can commit once. Deletion cannot interleave between checking it and writing.
    with state.repo.preview_lock:
        item = state.previews.get(preview_id)
        if not item or item[0] != body.workspace_id:
            raise AppError('preview', '导入预览已过期或不属于当前资料空间。', 404)
        result = state.repo.import_preview(body.workspace_id, item[1])
        del state.previews[preview_id]
        return result


@router.get('/conversations')
def conversations(request: Request, workspace_id: str):
    return request.app.state.repo.conversations(workspace_id)


@router.get('/messages')
def messages(request: Request, workspace_id: str, query: str = '', conversation_id: str | None = None, cursor: int = 0, limit: int = 100):
    return request.app.state.repo.messages(workspace_id, query[:1000], cursor, min(limit, 500), conversation_id)


@router.delete('/conversations/{cid}')
def delete(request: Request, cid: str, workspace_id: str):
    state = request.app.state
    with state.repo.preview_lock:
        result = state.repo.delete_conversation(workspace_id, cid)
        # Invalidate both pending previews and files still being parsed in this workspace.
        generations = state.repo.preview_generations
        generations[workspace_id] = generations.get(workspace_id, 0) + 1
        for pid, (wid, _) in list(state.previews.items()):
            if wid == workspace_id:
                del state.previews[pid]
        return result
