import os
import hashlib
from typing import List, Dict, Any, Optional, Tuple
from pathlib import Path
import tempfile
import shutil

from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.documents import Document
import PyPDF2
from openpyxl import load_workbook
import markdown
from bs4 import BeautifulSoup

from .config import settings


class FileProcessor:
    """文件处理器"""

    @staticmethod
    def get_file_hash(file_path: str) -> str:
        """获取文件的MD5哈希值"""
        hash_md5 = hashlib.md5()
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hash_md5.update(chunk)
        return hash_md5.hexdigest()

    @staticmethod
    def is_allowed_file(filename: str) -> bool:
        """检查文件类型是否允许"""
        allowed_extensions = {
            '.txt', '.md', '.markdown',
            '.pdf', '.docx', '.doc',
            '.xlsx', '.xls', '.csv',
            '.html', '.htm'
        }
        return Path(filename).suffix.lower() in allowed_extensions

    @staticmethod
    def get_file_size(file_path: str) -> int:
        """获取文件大小（字节）"""
        return os.path.getsize(file_path)


class DocumentExtractor:
    """文档内容提取器"""

    def extract_from_text(self, file_path: str) -> str:
        """从文本文件中提取内容"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                return f.read()
        except UnicodeDecodeError:
            # 尝试其他编码
            for encoding in ['gbk', 'gb2312', 'latin-1']:
                try:
                    with open(file_path, 'r', encoding=encoding) as f:
                        return f.read()
                except UnicodeDecodeError:
                    continue
            raise Exception(f"无法解码文件 {file_path}")

    def extract_from_pdf(self, file_path: str) -> str:
        """从PDF文件中提取文本"""
        try:
            text = ""
            with open(file_path, 'rb') as file:
                pdf_reader = PyPDF2.PdfReader(file)
                for page in pdf_reader.pages:
                    text += page.extract_text() + "\n"
            return text
        except Exception as e:
            raise Exception(f"提取PDF文件失败: {str(e)}")

    def extract_from_markdown(self, file_path: str) -> str:
        """从Markdown文件中提取内容"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                md_content = f.read()
            # 转换为HTML然后提取纯文本
            html = markdown.markdown(md_content)
            soup = BeautifulSoup(html, 'html.parser')
            return soup.get_text()
        except Exception as e:
            raise Exception(f"提取Markdown文件失败: {str(e)}")

    def extract_from_excel(self, file_path: str) -> str:
        """从Excel文件中提取内容"""
        try:
            text = ""
            wb = load_workbook(file_path, read_only=True)
            for sheet_name in wb.sheetnames:
                sheet = wb[sheet_name]
                text += f"工作表: {sheet_name}\n"
                for row in sheet.iter_rows(values_only=True):
                    row_text = "\t".join([str(cell) if cell is not None else "" for cell in row])
                    if row_text.strip():
                        text += row_text + "\n"
                text += "\n"
            wb.close()
            return text
        except Exception as e:
            raise Exception(f"提取Excel文件失败: {str(e)}")

    def extract_from_html(self, file_path: str) -> str:
        """从HTML文件中提取内容"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                html_content = f.read()
            soup = BeautifulSoup(html_content, 'html.parser')
            return soup.get_text()
        except Exception as e:
            raise Exception(f"提取HTML文件失败: {str(e)}")

    def extract_content(self, file_path: str) -> str:
        """根据文件类型提取内容"""
        if not os.path.exists(file_path):
            raise Exception(f"文件不存在: {file_path}")

        file_extension = Path(file_path).suffix.lower()

        extractors = {
            '.txt': self.extract_from_text,
            '.md': self.extract_from_markdown,
            '.markdown': self.extract_from_markdown,
            '.pdf': self.extract_from_pdf,
            '.xlsx': self.extract_from_excel,
            '.xls': self.extract_from_excel,
            '.html': self.extract_from_html,
            '.htm': self.extract_from_html,
        }

        extractor = extractors.get(file_extension)
        if not extractor:
            raise Exception(f"不支持的文件类型: {file_extension}")

        return extractor(file_path)


class DocumentManager:
    """文档管理器"""

    def __init__(self):
        self.upload_dir = Path(settings.upload_directory)
        self.upload_dir.mkdir(parents=True, exist_ok=True)

        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=settings.chunk_size,
            chunk_overlap=settings.chunk_overlap,
            length_function=len,
            separators=["\n\n", "\n", " ", ""]
        )

        self.extractor = DocumentExtractor()
        self.file_processor = FileProcessor()

    def save_uploaded_file(self, file_content: bytes, filename: str) -> str:
        """
        保存上传的文件

        Args:
            file_content: 文件二进制内容
            filename: 原始文件名

        Returns:
            保存后的文件路径
        """
        if not self.file_processor.is_allowed_file(filename):
            raise Exception(f"不支持的文件类型: {filename}")

        # 生成唯一文件名
        file_hash = hashlib.md5(file_content).hexdigest()
        file_extension = Path(filename).suffix
        safe_filename = f"{file_hash}_{filename[:50]}{file_extension}"
        file_path = self.upload_dir / safe_filename

        # 检查文件大小
        file_size = len(file_content)
        max_size = settings.max_file_size_mb * 1024 * 1024
        if file_size > max_size:
            raise Exception(f"文件大小超过限制 ({settings.max_file_size_mb}MB)")

        # 保存文件
        with open(file_path, 'wb') as f:
            f.write(file_content)

        return str(file_path)

    def process_file(self, file_path: str, metadata: Optional[Dict[str, Any]] = None) -> List[Document]:
        """
        处理文件并返回分割后的文档

        Args:
            file_path: 文件路径
            metadata: 额外的元数据

        Returns:
            分割后的文档列表
        """
        if metadata is None:
            metadata = {}

        # 提取文件信息
        file_path_obj = Path(file_path)
        file_name = file_path_obj.name
        file_extension = file_path_obj.suffix
        file_size = self.file_processor.get_file_size(file_path)
        file_hash = self.file_processor.get_file_hash(file_path)

        # 提取文件内容
        content = self.extractor.extract_content(file_path)

        # 创建基础文档
        base_metadata = {
            'source': file_name,
            'file_path': file_path,
            'file_type': file_extension,
            'file_size': file_size,
            'file_hash': file_hash,
            **metadata
        }

        # 创建文档并分割
        doc = Document(page_content=content, metadata=base_metadata)
        return self.text_splitter.split_documents([doc])

    def process_text_content(self, text: str, metadata: Optional[Dict[str, Any]] = None) -> List[Document]:
        """
        处理文本内容并返回分割后的文档

        Args:
            text: 文本内容
            metadata: 额外的元数据

        Returns:
            分割后的文档列表
        """
        if metadata is None:
            metadata = {}

        doc = Document(page_content=text, metadata=metadata)
        return self.text_splitter.split_documents([doc])

    def delete_file(self, file_path: str) -> bool:
        """
        删除文件

        Args:
            file_path: 文件路径

        Returns:
            是否删除成功
        """
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
                return True
            return False
        except Exception:
            return False

    def get_file_info(self, file_path: str) -> Optional[Dict[str, Any]]:
        """
        获取文件信息

        Args:
            file_path: 文件路径

        Returns:
            文件信息字典
        """
        try:
            if not os.path.exists(file_path):
                return None

            path_obj = Path(file_path)
            stat = os.stat(file_path)

            return {
                'name': path_obj.name,
                'path': file_path,
                'size': stat.st_size,
                'extension': path_obj.suffix,
                'hash': self.file_processor.get_file_hash(file_path),
                'created_time': stat.st_ctime,
                'modified_time': stat.st_mtime
            }
        except Exception:
            return None

    def list_uploaded_files(self) -> List[Dict[str, Any]]:
        """列出所有上传的文件"""
        files = []
        for file_path in self.upload_dir.iterdir():
            if file_path.is_file():
                file_info = self.get_file_info(str(file_path))
                if file_info:
                    files.append(file_info)
        return files


# 创建全局文档管理器实例
doc_manager = DocumentManager()