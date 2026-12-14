"""End-to-end command checks using the production toolbar widgets."""
from dataclasses import replace
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QPointF, QSettings, Qt, QTimer
from PySide6.QtGui import QColor, QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog, QFileDialog, QInputDialog, QMenu, QMessageBox, QPushButton, QToolButton

from cnc_lathe.curves import Bezier, Curve
from cnc_lathe.desktop import MainWindow
from cnc_lathe.dxf import write_lines
from cnc_lathe.geometry import bounds, group_bounds, segments
from cnc_lathe.lettering import Lettering
from cnc_lathe.project import Job, Line, Project
from cnc_lathe.reference_image import ReferenceImage, load_image
from cnc_lathe.region import ordered_wires, sample


@pytest.fixture
def drawing(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])

    def fail_dialog(parent,title,body,*args):
        pytest.fail(f"Unexpected {title}: {body}")

    monkeypatch.setattr(QMessageBox,"warning",fail_dialog)
    monkeypatch.setattr(QMessageBox,"information",fail_dialog)
    window = MainWindow(QSettings(str(tmp_path/"toolbar.ini"), QSettings.Format.IniFormat),
                        tmp_path/"recovery")
    window.show()
    window.activate()
    app.processEvents()
    yield window
    window.dirty = False
    window.close()
    app.processEvents()


def click(window,key):
    button = window.tools.findChild(QToolButton,key)
    assert button is not None and button.isEnabled(), key
    window.tools.ensureWidgetVisible(button)
    QTest.mouseClick(button,Qt.MouseButton.LeftButton,pos=button.rect().center())
    QApplication.processEvents()


def apply(window, key):
    assert window.precision.tool == key
    button = next(button for button in window.precision.findChildren(QPushButton) if button.text() == "Apply")
    QTest.mouseClick(button,Qt.MouseButton.LeftButton)
    QApplication.processEvents()
    assert window.precision is None


def load(window,entities,select=True):
    window.project = Project(entities)
    window.refresh()
    if select:
        for item in window.canvas.items:
            item.setSelected(True)


def box(x,y,w,h,group=None):
    return [replace(edge,group=group) for edge in segments([(x,y),(x+w,y),(x+w,y+h),(x,y+h)],True)]


@pytest.mark.parametrize(("key", "expected"), [
    ("center_job",(3,3)), ("center_job_x",(3,2)), ("center_job_y",(1,3)),
    ("align",(1,2)), ("align_right",(9,2)), ("align_top",(1,6)), ("align_bottom",(1,2)),
    ("align_centers",(5,4)), ("align_x",(5,2)), ("align_y",(1,4)),
    ("distribute",(1,2)), ("distribute_y",(1,2)),
])
def test_each_alignment_toolbar_button(drawing,key,expected):
    drawing.project = Project([Line(1,2,3,2),Line(3,3,5,3),Line(9,6,11,6)],
                              job=Job(width=16,height=10,datum="lower-left"))
    drawing.refresh()
    for item in drawing.canvas.items:
        item.setSelected(True)
    click(drawing,key)
    assert (drawing.project.lines[0].z1,drawing.project.lines[0].x1) == pytest.approx(expected)
    if key == "distribute":
        assert drawing.project.lines[1].z1 == 5
    if key == "distribute_y":
        assert drawing.project.lines[1].x1 == 4


def test_alignment_menu_toolbar(drawing):
    load(drawing,[Line(0,0,2,0),Line(3,2,6,2)])
    menu = next(menu for menu in drawing.findChildren(QMenu) if menu.title() == "Alignment")
    presented = []

    def choose():
        presented.extend(action.text() for action in menu.actions())
        rect = menu.actionGeometry(drawing.actions["align_right"])
        QTest.mouseClick(menu, Qt.MouseButton.LeftButton, pos=rect.center())
        menu.close()

    menu.aboutToShow.connect(lambda: QTimer.singleShot(0, choose))
    click(drawing,"alignment")
    assert len(presented) == 12
    assert [edge.z2 for edge in drawing.project.lines] == [6,6]


def test_new_and_setup_toolbar_retain_existing_geometry_on_cancel(drawing):
    original = Line(0,0,2,1)
    load(drawing,[original])
    click(drawing,"setup")
    assert drawing.setup_page is not None
    drawing.setup_page.cancelled.emit()
    assert drawing.project.lines == [original]
    click(drawing,"new")
    drawing.setup_page.commit()
    assert not drawing.project.lines
    assert not drawing.history


def test_dxf_import_toolbar_and_exact_entities(drawing,tmp_path,monkeypatch):
    source = tmp_path/"drawing.dxf"
    edge = Curve(1,2,3,1,rotation=25)
    write_lines(source,[edge])
    monkeypatch.setattr(QFileDialog,"getOpenFileName",lambda *args:(str(source),""))
    def accept():
        dialog = QApplication.activeModalWidget()
        if isinstance(dialog,QDialog):
            dialog.accept()
        else:
            QTimer.singleShot(5,accept)

    QTimer.singleShot(0,accept)
    click(drawing,"import")
    restored, = drawing.project.lines
    assert restored.bounds == pytest.approx(edge.bounds)
    assert isinstance(restored,Curve)


def test_bitmap_import_crop_trace_toolbar(drawing,tmp_path,monkeypatch):
    source = tmp_path/"reference.png"
    image = QImage(8,8,QImage.Format.Format_RGB32)
    image.fill(QColor("white"))
    for x in range(2,5):
        for y in range(2,5):
            image.setPixelColor(x,y,QColor("black"))
    assert image.save(str(source))
    monkeypatch.setattr(QFileDialog,"getOpenFileName",lambda *args:(str(source),""))
    click(drawing,"bitmap")
    reference, = drawing.project.lines
    assert isinstance(reference,ReferenceImage) and load_image(reference).width() == 8
    drawing.canvas.items[0].setSelected(True)
    monkeypatch.setattr(QInputDialog,"getText",lambda *args,**kwargs:("1,1,6,6",True))
    click(drawing,"crop")
    cropped, = drawing.project.lines
    assert load_image(cropped).width() == 6
    assert cropped.width == pytest.approx(reference.width*6/8)
    drawing.canvas.items[0].setSelected(True)
    monkeypatch.setattr(QInputDialog,"getInt",lambda *args:(128,True))
    click(drawing,"trace")
    assert len(drawing.project.lines) >= 5
    outline = group_bounds(drawing.project.lines[1:])
    assert (outline[2]-outline[0],outline[3]-outline[1]) == pytest.approx((reference.width*3/8,reference.height*3/8),rel=.03)


def test_fit_spacing_and_convert_text_toolbar(drawing):
    load(drawing,[Lettering(0,0,"CAD",1),Line(2,3,6,3)])
    click(drawing,"fit_text")
    text = drawing.project.lines[0]
    assert (text.z1,text.x1,text.width_limit) == (2,3,4)
    drawing.canvas.items[0].setSelected(True)
    click(drawing,"space_text")
    apply(drawing,"space_text")
    assert drawing.project.lines[0].curvature == 30
    drawing.canvas.items[0].setSelected(True)
    click(drawing,"vector_text")
    assert not any(isinstance(edge,Lettering) for edge in drawing.project.lines)
    assert len(drawing.project.lines) > 12


def test_selection_group_ungroup_properties_toolbar(drawing):
    load(drawing,[Line(0,0,3,0),Line(3,0,3,2)])
    click(drawing,"group")
    assert drawing.project.lines[0].group in {drawing.project.lines[1].group} - {None}
    click(drawing,"select")
    QTest.mouseClick(drawing.canvas.viewport(),Qt.MouseButton.LeftButton,
                     pos=drawing.canvas.mapFromScene(QPointF(1,0)))
    assert drawing.selection == [0,1]
    click(drawing,"ungroup")
    assert all(edge.group is None for edge in drawing.project.lines)
    drawing.canvas.items[0].setSelected(True)
    click(drawing,"properties")
    assert drawing.docks[3].isVisible()
    drawing.fields[2].setText("5")
    QTest.mouseClick(drawing.apply_properties,Qt.MouseButton.LeftButton)
    assert drawing.project.lines[0] == Line(0,0,5,0)


@pytest.mark.parametrize(("key","expected"),[("weld",7),("subtract",3),("intersect",1)])
def test_boolean_toolbar_commits_closed_geometry(drawing,key,expected):
    from shapely.geometry import Polygon

    load(drawing,box(0,0,2,2,"one")+box(1,1,2,2,"two"))
    click(drawing,key)
    wires = ordered_wires(drawing.project.lines,1e-7)
    assert sum(Polygon([p for edge in wire for p in list(sample(edge,1e-6).coords)[:-1]]).area for wire in wires) == pytest.approx(expected)
    drawing.undo()
    assert len(drawing.project.lines) == 8


def test_measure_validate_boundary_and_trim_region_toolbar(drawing):
    load(drawing,[Line(0,0,3,4)])
    click(drawing,"measure")
    assert "Selected length: 5 in" in drawing.log.toPlainText()
    click(drawing,"validate")
    assert "2 straight-chain ends" in drawing.log.toPlainText()
    click(drawing,"boundary")
    assert group_bounds(drawing.project.lines[1:]) == (0,0,3,4)
    load(drawing,box(0,0,2,2)+[Line(-1,1,4,1)])
    click(drawing,"trim_boundary")
    assert drawing.project.lines[-1] == Line(0,1,2,1)


@pytest.mark.parametrize("key",["join","join_straight","join_curve","join_move"])
def test_join_toolbar_creates_continuity(drawing,key,monkeypatch):
    load(drawing,[Line(0,0,1,0),Line(1.2,0,3,1)])
    monkeypatch.setattr(QInputDialog,"getDouble",lambda *args:(.3,True))
    click(drawing,key)
    result = drawing.project.lines
    assert (result[0].z2,result[0].x2) == pytest.approx((result[1].z1,result[1].x1))
    assert any(isinstance(edge,Bezier) for edge in result) is (key == "join_curve")


def test_fillet_fit_curves_and_nest_toolbar(drawing,monkeypatch):
    load(drawing,[Line(-3,0,0,0),Line(0,0,0,3)])
    monkeypatch.setattr(QInputDialog,"getItem",lambda *args:("Fillet",True))
    monkeypatch.setattr(QInputDialog,"getDouble",lambda *args:(.5,True))
    click(drawing,"fillet")
    assert drawing.project.lines[1].major == pytest.approx(.5)
    load(drawing,[Line(0,0,1,2),Line(1,2,3,3)])
    click(drawing,"fit_curves")
    assert all(isinstance(edge,Bezier) for edge in drawing.project.lines)
    assert drawing.project.lines[0].point(1) == (1,2)
    load(drawing,[Line(0,0,2,1),Line(3,2,5,3)])
    click(drawing,"nest")
    boxes = sorted(bounds(edge) for edge in drawing.project.lines)
    assert boxes[1][0] - boxes[0][2] == pytest.approx(.5)


@pytest.mark.parametrize("key",["array","path_array"])
def test_linear_and_guide_array_toolbar(drawing,key):
    source = [Line(0,0,2,0)] if key == "array" else [Line(0,0,2,0),Line(0,1,0,5)]
    load(drawing,source)
    click(drawing,key)
    apply(drawing,key)
    if key == "array":
        assert drawing.project.lines[-1] == Line(3,0,5,0)
    else:
        assert bounds(drawing.project.lines[-1]) == pytest.approx((0,4,0,6),abs=1e-9)


def test_snap_and_ortho_in_canvas_coordinates(drawing):
    load(drawing,[Line(-4,0,4,0),Line(0,-4,0,4)],select=False)
    canvas = drawing.canvas
    canvas.fit_drawing()
    point = canvas.mapToScene(canvas.mapFromScene(QPointF(.09,-.08)))
    drawing.actions["object_snap"].trigger()
    assert drawing.constrain_point(point.x(),-point.y()) == pytest.approx((0,0))
    drawing.actions["object_snap"].trigger()
    drawing.actions["snap"].trigger()
    drawing.snap_pitch = .25
    assert drawing.constrain_point(1.13,1.12) == (1.25,1)
    drawing.edit_vectors("line")
    drawing.precision.points.append((0,0))
    drawing.actions["orthogonal"].trigger()
    assert drawing.constrain_point(3.02,.48) == (3,0)


def test_multiline_box_and_cubic_text_guide(drawing,tmp_path):
    from cnc_lathe.lettering import fit_lettering
    click(drawing,"boxed_text")
    drawing.precision.fields[0].setPlainText("FIRST LINE\nSECOND LINE")
    apply(drawing,"boxed_text")
    label, = drawing.project.lines
    x,y,u,v = label.bounds
    assert 0 < u-x <= 2
    assert 0 < v-y <= 1
    guide = Bezier(1,2,1,5,5,5,5,2)
    fitted = fit_lettering(Lettering(0,0,"CURVE",.25),guide)
    assert (fitted.z1,fitted.x1) == (1,2)
    assert len(fitted.guide_points) > 20
    assert fitted.guide_points[-1] == (4,0)
    path = tmp_path/"curved-text.lathe.json"
    Project([fitted]).save(path)
    assert Project.load(path) == Project([fitted])
