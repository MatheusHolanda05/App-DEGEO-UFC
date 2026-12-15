"""Armazenamento de arquivos: disco local (dev) ou S3/Cloudflare R2 (producao)."""
import os
import re
import uuid

from .config import settings


def _s3():
    import boto3
    from botocore.config import Config
    return boto3.client(
        "s3", endpoint_url=settings.s3_endpoint_url,
        aws_access_key_id=settings.s3_access_key_id,
        aws_secret_access_key=settings.s3_secret_access_key,
        region_name="auto", config=Config(signature_version="s3v4"),
    )


def usa_s3() -> bool:
    return bool(settings.s3_bucket)


def nome_seguro(nome: str) -> str:
    nome = os.path.basename(nome or "arquivo").replace("\\", "_")
    nome = re.sub(r"[^\w.\- ()]", "_", nome, flags=re.UNICODE).strip(" .") or "arquivo"
    return nome[:150]


def salvar(aula_id: int, nome: str, fileobj, content_type: str) -> str:
    """Grava o arquivo e devolve a 'chave' guardada no banco."""
    chave = f"aulas/{aula_id}/{uuid.uuid4().hex}_{nome_seguro(nome)}"
    if usa_s3():
        _s3().upload_fileobj(fileobj, settings.s3_bucket, chave,
                             ExtraArgs={"ContentType": content_type or "application/octet-stream"})
    else:
        destino = os.path.join(settings.upload_dir, *chave.split("/"))
        os.makedirs(os.path.dirname(destino), exist_ok=True)
        with open(destino, "wb") as f:
            while True:
                bloco = fileobj.read(1024 * 1024)
                if not bloco:
                    break
                f.write(bloco)
    return chave


def url_s3(chave: str, nome: str) -> str:
    return _s3().generate_presigned_url(
        "get_object", ExpiresIn=3600,
        Params={"Bucket": settings.s3_bucket, "Key": chave,
                "ResponseContentDisposition": f'inline; filename="{nome_seguro(nome)}"'})


def caminho_local(chave: str) -> str:
    base = os.path.abspath(settings.upload_dir)
    caminho = os.path.abspath(os.path.join(base, *chave.split("/")))
    if not caminho.startswith(base + os.sep):  # protege contra path traversal
        raise ValueError("chave inválida")
    return caminho


def apagar(chave: str) -> None:
    try:
        if usa_s3():
            _s3().delete_object(Bucket=settings.s3_bucket, Key=chave)
        else:
            os.remove(caminho_local(chave))
    except Exception:
        pass
