import json
from os import name
import sys
from pathlib import Path

from PySide6.QtCore import Qt, QSize # type: ignore
from PySide6.QtWidgets import ( # type: ignore
    QApplication, QAbstractItemView, QComboBox, QFileDialog, QHBoxLayout,
    QInputDialog, QLabel, QListWidget, QListWidgetItem, QMainWindow,
    QMessageBox, QPushButton, QSplitter, QTabWidget, QVBoxLayout, QWidget,
    QTreeWidget, QTreeWidgetItem, QProxyStyle, QStyle, QStyleOption, 
    QHeaderView, QToolButton, QStyledItemDelegate, QStyleOptionViewItem, QLineEdit
)
from PySide6.QtGui import QShortcut, QKeySequence, QIcon, QPixmap, QPainter # type: ignore

BASE_DIR = getattr(sys, "frozen", False) and Path(sys.executable).resolve().parent or Path(__file__).resolve().parent
INDENT_ROLE = Qt.ItemDataRole.UserRole + 1

TITLE = "매크로 에디터"

class TreeStyle(QProxyStyle):
    def drawPrimitive(self, element, option, painter, widget=None):
        if element == QStyle.PrimitiveElement.PE_IndicatorBranch:
            if option.state & QStyle.StateFlag.State_Children:
                option = QStyleOption(option)

                rect = option.rect
                rect.setLeft(rect.right() - 5)
                option.rect = rect

        super().drawPrimitive(element, option, painter, widget)

class IndentDelegate(QStyledItemDelegate):
    def paint(self, painter, option, index):
        indent = index.data(INDENT_ROLE) or 0

        opt = QStyleOptionViewItem(option)
        opt.rect.adjust(indent, 0, 0, 0)

        super().paint(painter, opt, index)

    def sizeHint(self, option, index):
        size = super().sizeHint(option, index)
        indent = index.data(INDENT_ROLE) or 0

        size.setWidth(size.width() + indent)
        return size


def read_json(path):
    with path.open('r', encoding='utf-8') as f:
        return json.load(f)


def write_json(path, data):
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    tmp.replace(path)


def rename_type(type, reverse=False):
    if reverse:
        if type == "multi_macros": 
            return "multi_macro"
        elif type == "macros": 
            return "macro"
        elif type == "sequences": 
            return "sequence"
        elif type == "conditions":
            return "condition"
        else: 
            return type

    if type == "multi_macro": 
        return "multi_macros"
    elif type == "macro": 
        return "macros"
    elif type == "sequence": 
        return "sequences"
    elif type == "condition":
        return "conditions"
    else: 
        return type


class Editor(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('매크로 에디터')
        self.resize(1600, 900)
        self.color = Qt.black

        # 파일 로드
        self.macro = read_json(BASE_DIR / 'ef2/data.json')
        self.pos = read_json(BASE_DIR / 'ef2/pos.json')
        self.changed = False

        self.icons = {
            name: QIcon(f"{str(BASE_DIR)}/assets/{name}.png")
            for name in [
                "pos",
                "check",
                "swipe",
                "delay",
                "sequence",
                "macro",
                "multi_macro",
                "condition"
            ]
        }

        # 루트
        root = QWidget()

        # vertical layout
        layout = QVBoxLayout(root)
        # inner layout
        splitter = QSplitter(Qt.Orientation.Horizontal)
        layout.addWidget(splitter)

        # 화면 생성
        self.init_tree(splitter)
        self.init_screen(splitter)
        self.init_bottom(layout)

        splitter.setSizes([150, 500])
        layout.setStretch(0, 1)
        self.setCentralWidget(root)
        self.setWindowOpacity(0.95)



    def init_tree(self, parent):
        self.tree = QTreeWidget()
        self.tree.setIconSize(QSize(20, 20))
        self.tree.setColumnCount(2)
        self.tree.setColumnWidth(0, 100)
        self.tree.setIndentation(20)
        self.tree.setHeaderHidden(True)

        header = self.tree.header()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)

        self.tree.setColumnWidth(1, 28)

        self.tree_style = TreeStyle()
        self.tree_style.setParent(self.tree)
        self.tree.setStyle(self.tree_style)
        self.tree.setExpandsOnDoubleClick(False)

        self.clicked_item = None
        self.tree.itemClicked.connect(self.tree_item_clicked)
        self.refresh_tree()

        parent.addWidget(self.tree)


    def tree_item_clicked(self, item, _):
        data = item.data(0, Qt.ItemDataRole.UserRole)
        if data is None:
            return

        if data.get("type") == "root":
            return

        self.clicked_item = data
        self.refresh_steps()
        self.refresh_action_kinds()
        self.refresh_actions()


    def add_tree_item(self, parent, type, name, data=None, pos=[]):
        item = QTreeWidgetItem(parent, [])
        self.create_tree_item(item, type, name)

        item.setData(0, Qt.ItemDataRole.UserRole, {
            "type": type,
            "name": name,
            "data": data,
            "pos": pos,
        })

        if type == "multi_macro":
            macros = self.macro["multi_macros"][name]
            children = [{"type": "condition", "name": m} for m in macros]
        elif type == "macro":
            children = self.macro["macros"][name]
        elif type == "sequence":
            children = self.macro["sequences"][name]
        elif type == "condition":
            parent_data = parent.data(0, Qt.ItemDataRole.UserRole)
            children = self.macro["multi_macros"][parent_data["name"]][name]
        else:
            return item

        for child in children:
            self.add_tree_item(
                item,
                child["type"],
                child["name"],
                data=child.get("data"),
                pos=pos + [{"type": type, "name": name}],
            ) 

        return item


    def create_tree_item(self, item, type, name):
        widget = QWidget()
        widget.setAutoFillBackground(False)
        widget.setStyleSheet("background-color: transparent;")

        layout = QHBoxLayout(widget)

        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        # 타입 아이콘
        icon = QLabel()
        icon.setPixmap(self.icons[type].pixmap(20, 20))
        icon.setFixedSize(20, 20)
        layout.addWidget(icon)

        # 이름
        label = QLabel(name)
        layout.addWidget(label)
        self.tree.setItemWidget(item, 0, widget)


    def refresh_tree(self):
        self.tree.clear()

        root = QTreeWidgetItem(self.tree, ["ef2"])
        multi_macro_root = QTreeWidgetItem(root)
        multi_macro_root.setData(0, Qt.ItemDataRole.UserRole, {"type": "root", "name": "multi_macros"})

        macro_root = QTreeWidgetItem(root)
        macro_root.setData(0, Qt.ItemDataRole.UserRole, {"type": "root", "name": "macros"})

        sequence_root = QTreeWidgetItem(root)
        sequence_root.setData(0, Qt.ItemDataRole.UserRole, {"type": "root", "name": "sequences"})

        for name in self.macro.get("multi_macros", []):
            self.add_tree_item(multi_macro_root, "multi_macro", name)
            
        for name in self.macro.get("macros", []):
            self.add_tree_item(macro_root, "macro", name)

        for name in self.macro.get("sequences", []):
            self.add_tree_item(sequence_root, "sequence", name)

        self.create_item_widget(multi_macro_root, "multi_macros")
        self.create_item_widget(macro_root, "macros")
        self.create_item_widget(sequence_root, "sequences")


    def create_item_widget(self, item, name):
        widget = QWidget()
        widget.setAutoFillBackground(False)
        widget.setStyleSheet("background-color: transparent;")

        layout = QHBoxLayout(widget)

        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        label = QLabel(name)
        layout.addWidget(label)

        # 자식 추가 버튼
        btn = QToolButton()
        btn.setText("+")
        btn.setAutoRaise(True)
        btn.setFixedSize(20, 20)
        btn.setToolTip("자식 노드 추가")

        btn.clicked.connect(lambda: self.add_child_node(name))
        layout.addWidget(btn)

        # 남은 공간을 오른쪽으로 밀어냄
        layout.addStretch(1)
        self.tree.setItemWidget(item, 0, widget)


    def add_child_node(self, name):
        new, ok = QInputDialog.getText(
            self,
            f"{name} 추가",
            "이름을 입력하세요:"
        )

        if new:
            if name in ("macros", "sequences"):
                self.macro[name][new] = []
            elif name == "multi_macros":
                self.macro[name][new] = {}
            else:
                return
            
            self.refresh_node("root", name)
            self.mark()


    def iter_tree_items(self, parent=None):
        if parent is None:
            parent = self.tree.invisibleRootItem()

        for i in range(parent.childCount()):
            item = parent.child(i)

            yield item
            yield from self.iter_tree_items(item)


    def refresh_node(self, parent_type, parent_name):
        targets = []

        for item in self.iter_tree_items():
            data = item.data(0, Qt.ItemDataRole.UserRole)

            if not data:
                continue

            if (data["type"] == parent_type and data["name"] == parent_name):
                targets.append(item)

        for item in targets:
            expanded = item.isExpanded()
            item.takeChildren()

            data = item.data(0, Qt.ItemDataRole.UserRole)
            if parent_type == "root":
                for name in self.macro[parent_name]:
                    self.add_tree_item(item, rename_type(parent_name, reverse=True), name)
            elif parent_type == "multi_macro":
                macros = self.macro["multi_macros"][parent_name]
                children = [
                    {
                        "type": "condition", 
                        "name": m, 
                    } for m in macros
                ]
                for child in children:
                    self.add_tree_item(
                        item,
                        child["type"],
                        child["name"],
                        pos=data["pos"] + [{"type": parent_type, "name": parent_name}],
                    ) 
            elif parent_type == "condition":
                children = self.macro["multi_macros"][data["pos"][0]["name"]][data["name"]]
                for child in children:
                    self.add_tree_item(
                        item,
                        child["type"],
                        child["name"],
                        pos=data["pos"] + [{"type": parent_type, "name": parent_name}],
                    )
            else:
                children = self.macro[rename_type(parent_type)][parent_name]
                for child in children:
                    self.add_tree_item(
                        item,
                        child["type"],
                        child["name"],
                        pos=data["pos"] + [{"type": parent_type, "name": parent_name}],
                    )

            item.setExpanded(expanded)


    def init_screen(self, parent):
        # 내부 레이아웃
        widget = QWidget()
        center_layout = QHBoxLayout(widget)

        # 실행 순서 표시
        self.init_steps(center_layout)
        self.init_actions(center_layout)
        parent.addWidget(widget)


    def init_bottom(self, layout: QVBoxLayout):
        widget = QWidget()
        bottom = QHBoxLayout(widget)
        self.status = QLabel('기존 JSON 데이터를 불러왔습니다.')
        bottom.addWidget(self.status, 1)

        save_btn = QPushButton('JSON 저장 (Ctrl+S)')
        save_btn.clicked.connect(self.save)
        bottom.addWidget(save_btn)

        layout.addWidget(widget)
        QShortcut(QKeySequence.Save, self, activated=self.save)


    # def rename_data(self, label, type):
    #     old = self.selected_data(type)
    #     if not old: 
    #         return
        
    #     name, ok = QInputDialog.getText(self, '이름 변경', '새 이름:', text=old)
    #     name = name.strip()
    #     if not ok or not name or name == old: 
    #         return
        
    #     if name in self.macro[type]:
    #         QMessageBox.warning(self, '중복', f'이미 존재하는 {label}입니다.')
    #         return
        
    #     self.macro[type] = {(name if name == old else value) : value for name, value in self.macro[type].items()}
    #     if type == "sequences":
    #         for blocks in self.macro["macros"].values():
    #             for block in blocks:
    #                 if block['sequence'] == old: block['sequence'] = name

    #     self.mark()
    #     self.refresh_data(type, select=name)

    #     # 매크로에 들어가는 시퀀스 이름 새로고침
    #     if type == "sequences":
    #         self.refresh_data("macros")


    # def delete_data(self, label, type):
    #     name = self.selected_data(type)
    #     if not name: 
    #         return

    #     if type == "sequences":
    #         used = [k for k, blocks in self.macro["macros"].items() if any(b['sequence'] == name for b in blocks)]
    #         if used:
    #             QMessageBox.warning(self, '삭제 불가', '다음 매크로에서 사용 중입니다: ' + ', '.join(used))
    #             return
        
    #     if QMessageBox.question(self, '삭제', f'"{name}" {label}를 삭제할까요?') != QMessageBox.Yes: 
    #         return
        
    #     del self.macro[type][name]

    #     self.mark()
    #     self.refresh_data(type)


    def init_steps(self, layout):
        # 중앙 컨테이너
        center = QVBoxLayout()
        center.addWidget(
            QLabel(f'선택한 {self.clicked_item["name"]}의 실행 순서' if self.clicked_item else f'선택 시 실행 순서 표시')
        )
        # 순서 목록
        self.steps = QTreeWidget()
        self.steps.setIconSize(QSize(30, 30))
        self.steps.setColumnCount(2)
        self.steps.setColumnWidth(1, 600)
        self.steps.setHeaderHidden(True)
        self.steps.setIndentation(20)

        header = self.steps.header()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)

        tree_style = TreeStyle()
        tree_style.setParent(self.steps)
        self.steps.setStyle(tree_style)
        # self.steps.itemClicked.connect(self.refresh_action_kinds)
        self.clicked_step = None
        self.steps.itemClicked.connect(self.step_item_clicked)

        center.addWidget(self.steps)

        # 하단 버튼
        bottom_row = QHBoxLayout()
        bottom_row.addWidget(QPushButton('↑ 위로'))
        bottom_row.addWidget(QPushButton('↓ 아래로'))
        bottom_row.addWidget(QPushButton('제거'))
        center.addLayout(bottom_row)

        # 중앙 컨테이너 추가
        layout.addLayout(center, 3)


    def step_item_clicked(self, item, _):
        data = item.data(0, Qt.ItemDataRole.UserRole)
        if data is None:
            self.refresh_action_kinds()
            self.refresh_actions()
            return

        self.clicked_step = data
        
        self.refresh_action_kinds()
        self.refresh_actions()
        

    def init_actions(self, layout):
        # 오른쪽 컨테이너
        right = QVBoxLayout()
        right.addWidget(QLabel('저장된 데이터'), 0, Qt.AlignmentFlag.AlignTop)

        right_bottom = QVBoxLayout()
        right.addLayout(right_bottom, 1)

        self.action_list = QListWidget()
        self.action_list.itemDoubleClicked.connect(self.add_step)
        self.action_list.addItem('선택된 데이터가 없습니다.')

        self.action_kind = QComboBox()
        self.action_kind.currentIndexChanged.connect(self.refresh_actions)

        self.action_filter = QComboBox()
        self.action_filter.setEditable(True)
        self.action_filter.setInsertPolicy(QComboBox.NoInsert)
        self.action_filter.lineEdit().setPlaceholderText('목록에서 선택하거나 검색')
        self.action_filter.lineEdit().textEdited.connect(self.filter_actions)

        right_bottom.addWidget(self.action_kind)
        right_bottom.addWidget(self.action_filter)
        right_bottom.addWidget(self.action_list)

        label = QWidget()
        label.setLayout(QHBoxLayout())
        label.layout().addWidget(QLabel('선택한 동작을 실행 순서에 추가'))
        right.addWidget(label, 0)
        layout.addLayout(right, 2)


    def get_compare_symbol(self, compare):
        if compare == "lower":
            return "<"
        elif compare == "higher":
            return ">"
        else:
            return ""


    def add_inner_step(self, list_item, condition, macro_data):
        inner_widget = QWidget()
        inner_layout = QHBoxLayout(inner_widget)
        inner_layout.setContentsMargins(4, 2, 4, 2)
        inner_layout.addStretch(1)

        if self.macro["header"]["conditions"][condition]["type"] != "condition":
            inner_condition_value = QLineEdit()
            inner_condition_value.setPlaceholderText(condition)
            inner_condition_value.setFixedWidth(70)
            inner_condition_value.setText(str(macro_data["goal"]))
            inner_condition_value.setToolTip("조건 값")
            inner_condition_value.setObjectName("condition_value")
            inner_condition_value.textChanged.connect(
                lambda: self.change_step(list_item, "condition_value")
            )

            inner_layout.addWidget(QLabel("조건: "))
            inner_layout.addWidget(inner_condition_value)

        inner_ignore_type_combo = QComboBox()
        inner_ignore_type_combo.setFixedWidth(70)
        inner_ignore_type_combo.addItems(["None", *self.macro["header"]["conditions"]])
        inner_ignore_type_combo.setCurrentText(
            macro_data["ignore"]["type"] if macro_data.get("ignore", None) else "None"
        )
        inner_ignore_type_combo.setToolTip("스킵 조건")
        inner_ignore_type_combo.setObjectName("ignore_condition")
        inner_ignore_type_combo.currentIndexChanged.connect(
            lambda index: self.change_step(list_item, "ignore_condition", index=index)
        )

        inner_ignore_comp_combo = QComboBox()
        inner_ignore_comp_combo.setFixedWidth(40)
        inner_ignore_comp_combo.addItems(["<", ">"])
        inner_ignore_comp_combo.setCurrentText(
            self.get_compare_symbol(macro_data["ignore"]["compare"]) if macro_data.get("ignore", None) else "<"
        )
        inner_ignore_comp_combo.setLabelDrawingMode(
            QComboBox.LabelDrawingMode.UseDelegate
        )
        inner_ignore_comp_combo.setToolTip("스킵 조건 비교")
        inner_ignore_comp_combo.setObjectName("ignore_compare")
        inner_ignore_comp_combo.currentIndexChanged.connect(
            lambda index: self.change_step(list_item, "ignore_compare", index=index)
        )

        inner_ignore_value = QLineEdit()
        inner_ignore_value.setPlaceholderText("Value")
        inner_ignore_value.setFixedWidth(70)
        inner_ignore_value.setText(
            str(macro_data["ignore"]["value"]) if macro_data.get("ignore", None) else ""
        )
        inner_ignore_value.setToolTip("스킵 조건 값")
        inner_ignore_value.setObjectName("ignore_value")
        inner_ignore_value.textChanged.connect(
            lambda: self.change_step(list_item, "ignore_value")
        )

        inner_layout.addWidget(QLabel("  스킵: "))
        inner_layout.addWidget(inner_ignore_type_combo)
        inner_layout.addWidget(inner_ignore_comp_combo)
        inner_layout.addWidget(inner_ignore_value)

        self.steps.setItemWidget(list_item, 1, inner_widget)


    def change_step(self, item, name, index=None):
        if index:
            widget = self.steps.itemWidget(item, 1).findChild(QComboBox, name)
            text = widget.itemText(index)
        else:
            widget = self.steps.itemWidget(item, 1).findChild(QLineEdit, name)
            text = widget.text()

        data = item.data(0, Qt.ItemDataRole.UserRole)
        multi_macro_name = data["pos"][0]["name"]
        condition_name = data["pos"][1]["name"]
        macro_index = data["index"]

        if name == "condition_value":
            self.macro["multi_macros"][multi_macro_name][condition_name][macro_index]["goal"] = text
        elif name == "ignore_condition":
            if not self.macro["multi_macros"][multi_macro_name][condition_name][macro_index].get("ignore", None):
                self.macro["multi_macros"][multi_macro_name][condition_name][macro_index]["ignore"] = {
                    "type": text,
                    "compare": "lower" if text == "<" else "higher",
                    "value": ""
                }
            else:
                self.macro["multi_macros"][multi_macro_name][condition_name][macro_index]["ignore"]["type"] = text
        elif name == "ignore_compare":
            if not self.macro["multi_macros"][multi_macro_name][condition_name][macro_index].get("ignore", None):
                self.macro["multi_macros"][multi_macro_name][condition_name][macro_index]["ignore"] = {
                    "type": "None",
                    "compare": "lower" if text == "<" else "higher",
                    "value": ""
                }
            else:
                self.macro["multi_macros"][multi_macro_name][condition_name][macro_index]["ignore"]["compare"] = "lower" if text == "<" else "higher"
        elif name == "ignore_value":
            if not self.macro["multi_macros"][multi_macro_name][condition_name][macro_index].get("ignore", None):
                self.macro["multi_macros"][multi_macro_name][condition_name][macro_index]["ignore"] = {
                    "type": "None",
                    "compare": "lower",
                    "value": text
                }
            else:
                self.macro["multi_macros"][multi_macro_name][condition_name][macro_index]["ignore"]["value"] = text

        self.mark()


    def add_step(self):
        clicked_action = self.action_list.currentItem()
        if not clicked_action:
            return

        data = clicked_action.data(Qt.ItemDataRole.UserRole)
        if not data:
            return

        type = data.get("type")
        name = data.get("name")

        parent_data = self.clicked_step
        pos = parent_data["pos"]
        parent_type = rename_type(parent_data["type"])
        parent_name = parent_data["name"]

        if parent_type == "multi_macros":
            if self.macro[parent_type][parent_name].get(name, None) is not None:
                return
                        
            self.macro[parent_type][parent_name][name] = []

        elif parent_type == "conditions":
            data = {"type": type, "name": name, "goal": ""}
            self.macro["multi_macros"][pos[0]["name"]][parent_name].append(data)

            parent_type = "multi_macros"
            parent_name = pos[0]["name"]
        elif parent_type == "macros":
            self.macro[parent_type][parent_name].append({"type": type, "name": name})
        elif parent_type == "sequences":
            if type == "delay":
                self.macro[parent_type][parent_name].append({"type": type, "name": name, "seconds": 1})
            else:
                self.macro[parent_type][parent_name].append({"type": type, "name": name})

        self.refresh_node(parent_data["type"], parent_data["name"])
        self.refresh_steps()
        self.mark()
        

    def create_step_tree_item(self, item, type, name, data):
        widget = QWidget()
        widget.setAutoFillBackground(False)
        widget.setStyleSheet("background-color: transparent;")

        layout = QHBoxLayout(widget)

        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        # 타입 아이콘
        icon = QLabel()
        icon.setPixmap(self.icons[type].pixmap(30, 30))
        icon.setFixedSize(30, 30)
        layout.addWidget(icon)

        # 이름
        label = QLabel(name) if type != "check" else QLabel(f"조건: {name} = TRUE 일시")
        font = label.font()
        font.setPointSize(16)
        label.setFont(font)
        label.setStyleSheet("font-weight: bold;")
        layout.addWidget(label)

        if type == "check":
            icon = QLabel()
            icon.setPixmap(self.icons[data["type"]].pixmap(30, 30))
            icon.setFixedSize(30, 30)
            layout.addWidget(icon)

            label = QLabel(data["name"])
            font = label.font()
            font.setPointSize(16)
            label.setFont(font)
            label.setStyleSheet("font-weight: bold;")
            layout.addWidget(label)

        item.setSizeHint(0, QSize(0, 50))
        self.steps.setItemWidget(item, 0, widget)
    

    def refresh_steps(self):
        if self.clicked_item is None:
            return

        self.steps.clear()
        data = self.clicked_item
        type = rename_type(data["type"])
        name = data["name"]

        if type == "multi_macros":
            macros = self.macro[type][name]
        elif type == "conditions":
            macros = self.macro["multi_macros"][data["pos"][0]["name"]][name]
        elif type in ("macros", "sequences"):
            macros = self.macro[type][name]
        else:
            parent = data["pos"][len(data["pos"]) - 1]
            macros = self.macro[rename_type(parent["type"])][parent["name"]]

        self.refresh_steps_recursive(self.steps, type, name, macros, data["pos"])


    def refresh_steps_recursive(self, parent, type, name, data, pos, inner=None, depth=0):
        item = QTreeWidgetItem(parent, [])
        self.create_step_tree_item(item, rename_type(type, reverse=True), name, data)
        if depth < 2:
            item.setExpanded(True)

        if inner:
            item.setData(0, Qt.ItemDataRole.UserRole, {
                "type": rename_type(type, reverse=True), "name": name, "pos": pos, "index": inner["index"]
            })
            self.add_inner_step(item, inner["name"], inner["data"])
        else:
            item.setData(0, Qt.ItemDataRole.UserRole, {
                "type": rename_type(type, reverse=True), "name": name, "pos": pos
            })

        if type == "multi_macros":
            for step in data:
                self.refresh_steps_recursive(
                    item,
                    "conditions", 
                    step, 
                    data[step], 
                    pos + [{"type": type, "name": name}],
                    depth=depth + 1
                )

        elif type == "conditions":
            for idx, step in enumerate(data):
                self.refresh_steps_recursive(
                    item,
                    "macros", 
                    step['name'], 
                    self.macro["macros"][step['name']], 
                    pos + [{"type": "condition", "name": name}], 
                    inner = {"name": name, "data": step, "index": idx},
                    depth=depth + 1
                )

        elif type == "macros":
            for step in data:
                self.refresh_steps_recursive(
                    item,
                    "sequences", 
                    step['name'], 
                    self.macro["sequences"][step['name']],
                    pos + [{"type": type, "name": name}],
                    depth=depth + 1
                )
        elif type == "sequences":
            for step in data:
                if step['type'] == "delay":
                    data = ["delay", step.get('seconds', '')]
                elif step['type'] == "pos" or step['type'] == "swipe":
                    data = self.pos[step['name']]
                elif step['type'] == "check":
                    data = step['data']

                self.refresh_steps_recursive(
                    item,
                    step['type'], 
                    step['name'], 
                    data,
                    pos + [{"type": type, "name": name}],
                    depth=depth + 1
                )


    def refresh_action_kinds(self):
        self.action_kind.clear()

        if self.clicked_step is None:
            return
        
        type = self.clicked_step.get("type", None)
        if type is None:
            return
        
        if type == "multi_macro":
            types = ["condition"]
            for item in types:
                self.action_kind.addItem(self.icons[item], item)
        elif type == "condition":
            types = ["macro"]
            for item in types:
                self.action_kind.addItem(self.icons[item], item)
        elif type == "macro":
            types = ["sequence"]
            for item in types:
                self.action_kind.addItem(self.icons[item], item)
        elif type == "sequence":
            types = ["pos", "swipe", "delay"]
            for item in types:
                self.action_kind.addItem(self.icons[item], item)

        self.action_kind.setCurrentIndex(0)
        

    def refresh_actions(self):
        self.action_list.clear()

        type = self.action_kind.currentText().lower().strip()
        if not type:
            self.action_list.addItem('선택된 데이터가 없습니다.')
            return

        if type == "pos":
            for name in self.pos:
                click_type = self.pos[name][0]
                if click_type == "click":
                    widget = QListWidgetItem(self.icons["pos"], name)
                    widget.setData(Qt.ItemDataRole.UserRole, {"type": "pos", "name": name})
                    self.action_list.addItem(widget)
        elif type == "swipe":
            for name in self.pos:
                click_type = self.pos[name][0]
                if click_type == "swipe":
                    widget = QListWidgetItem(self.icons["swipe"], name)
                    widget.setData(Qt.ItemDataRole.UserRole, {"type": "swipe", "name": name})
                    self.action_list.addItem(widget)
        elif type == "delay":
            widget = QListWidgetItem(self.icons["delay"], "1초")
            widget.setData(Qt.ItemDataRole.UserRole, {"type": "delay", "name": "딜레이", "seconds": 1})
            self.action_list.addItem(widget)
        elif type == "condition":
            for items in self.macro["header"]:
                for item in self.macro["header"][items]:
                    widget = QListWidgetItem(self.icons["condition"], item)
                    widget.setData(Qt.ItemDataRole.UserRole, {
                        "type": "condition", 
                        "name": item, 
                        "data_type": self.macro["header"][items][item]["type"]
                        })
                    self.action_list.addItem(widget)
        else:
            for item in self.macro[rename_type(type)]:
                widget = QListWidgetItem(self.icons[type], item)
                widget.setData(Qt.ItemDataRole.UserRole, {"type": type, "name": item})
                self.action_list.addItem(widget)


    # 동작 검색
    def filter_actions(self, query):
        for i in range(self.action_list.count()):
            item = self.action_list.item(i)
            item.setHidden(query.casefold() not in item.text().casefold())


    def mark(self):
        self.changed = True
        self.status.setText('저장되지 않은 변경사항이 있습니다.')
        self.setWindowTitle(f'{TITLE} *')


    def save(self):
        try:
            write_json(BASE_DIR / 'ef2/data.json', self.macro)
        except Exception as e:
            QMessageBox.critical(self, '저장 실패', str(e))
            return
        self.changed = False
        self.setWindowTitle(TITLE)
        self.status.setText('data.json 저장 완료')


    def closeEvent(self, event):
        if self.changed:
            answer = QMessageBox.question(self, '저장되지 않은 변경사항', '변경사항을 저장할까요?', QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel, QMessageBox.Save)
            if answer == QMessageBox.Cancel:
                event.ignore(); return
            if answer == QMessageBox.Save:
                self.save()
                if self.changed:
                    event.ignore(); return
        event.accept()


if __name__ == '__main__':
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setWindowIcon(QIcon(str(BASE_DIR / "favicon.ico")))
    app.setStyleSheet("""
        QWidget {
            background-color: transparent;
            color: #e4e4e7;
            font-size: 13px;
        }

        QMainWindow, QDialog {
            background-color: #18181b;
        }

        QTreeWidget, QListWidget, QTableWidget {
            background-color: #27272a;
            color: #e4e4e7;
            border: 1px solid #3f3f46;
            border-radius: 6px;
            outline: none;
        }

        QTreeWidget::item, QListWidget::item {
            padding: 6px;
        }

        QTreeWidget::item:selected,
        QListWidget::item:selected,
        QTableWidget::item:selected {
            background-color: #3b4260;
            color: #ffffff;
        }

        QPushButton {
            background-color: #3f3f46;
            color: #f4f4f5;
            border: 1px solid #52525b;
            border-radius: 6px;
            padding: 7px 12px;
        }

        QPushButton:hover {
            background-color: #52525b;
        }

        QPushButton:pressed {
            background-color: #6366f1;
        }

        QPushButton:disabled {
            background-color: #27272a;
            color: #71717a;
        }

        QLineEdit, QSpinBox, QDoubleSpinBox,
        QComboBox, QTextEdit {
            background-color: #27272a;
            color: #f4f4f5;
            border: 1px solid #52525b;
            border-radius: 5px;
            padding: 5px;
            selection-background-color: #4f46e5;
        }

        QLineEdit:focus, QSpinBox:focus,
        QDoubleSpinBox:focus, QComboBox:focus {
            border: 1px solid #818cf8;
        }

        QComboBox QAbstractItemView {
            background-color: #27272a;
            color: #f4f4f5;
            selection-background-color: #3b4260;
        }

        QTabWidget::pane {
            border: 1px solid #3f3f46;
            background-color: #18181b;
        }

        QTabBar::tab {
            background-color: #27272a;
            color: #a1a1aa;
            padding: 9px 18px;
            border: 1px solid #3f3f46;
        }

        QTabBar::tab:selected {
            background-color: #3f3f46;
            color: #ffffff;
        }

        QHeaderView::section {
            background-color: #27272a;
            color: #e4e4e7;
            padding: 6px;
            border: 1px solid #3f3f46;
        }

        QMenuBar, QMenu {
            background-color: #27272a;
            color: #e4e4e7;
        }

        QMenu::item:selected {
            background-color: #3f3f46;
        }

        QScrollBar:vertical {
            background-color: #18181b;
            width: 10px;
        }

        QScrollBar::handle:vertical {
            background-color: #52525b;
            border-radius: 5px;
            min-height: 20px;
        }

        QScrollBar::add-line, QScrollBar::sub-line {
            height: 0px;
            width: 0px;
        }

        QSplitter::handle {
            background-color: #3f3f46;
        }

        QToolButton {
            border: none;
            border-radius: 4px;
            font-size: 18px;
        }

        QToolButton:hover {
            background: rgba(128, 128, 128, 0.2);
        }

        QToolButton:pressed {
            background: rgba(128, 128, 128, 0.4);
        }
    """)

    window = Editor()
    window.show()
    sys.exit(app.exec())
