"""Hilbert curve pattern: calculation and drawing through the KiCad IPC API (kicad-python)."""

import math

from kipy.board_types import ArcTrack, BoardSegment, BoardText, Group, Track
from kipy.geometry import Vector2
from kipy.proto.board.board_types_pb2 import BL_Cmts_User, BL_Dwgs_User, BL_F_Cu
from kipy.proto.common.types.enums_pb2 import HA_LEFT, VA_TOP
from kipy.util.units import from_mm


def _pt(p):
    return Vector2.from_xy_mm(float(p[0]), float(p[1]))


class Hilbert(object):
    """Square Hilbert curve heater pattern."""

    def __init__(self, board):
        self.board = board
        self.order = 2
        self.trace_width = 0.2         # mm
        self.trace_thickness_oz = 1    # oz/ft^2
        self.T_trace = 25              # trace operating temperature, C
        self.size = 100                # mm
        self.voltage = 12              # V
        self.corner_radius = 0.0       # mm, 0 = sharp corners
        self.net = None                # kipy Net, or None for no net

        # net name -> kipy Net
        self.nets = {n.name: n for n in self.board.get_nets()}
        self.calculate()

    # ---- geometry -----------------------------------------------------------------

    def _pattern(self, p):
        pattern = [[0, 0],
                   [0, 1],
                   [1, 1],
                   [1, 0]]

        index = p & 0b0011
        ptr = list(pattern[index])

        for x in range(1, self.order):
            p >>= 2
            index = p & 0b0011
            _len = pow(2, x)

            if index == 0:
                ptr[0], ptr[1] = ptr[1], ptr[0]
            elif index == 1:
                ptr[1] += _len
            elif index == 2:
                ptr[0] += _len
                ptr[1] += _len
            elif index == 3:
                ptr[0], ptr[1] = ptr[1], ptr[0]
                ptr[0] = _len - 1 - ptr[0]
                ptr[1] = _len - 1 - ptr[1]
                ptr[0] += _len
        return ptr

    def _points(self):
        # Hilbert curve vertices in grid units
        return [self._pattern(i) for i in range(self.edges)]

    def calculate(self):
        self.trace_thickness = self.trace_thickness_oz * 0.0347
        self.N = 2 ** self.order
        self.edges = self.N * self.N

        self.segment_len = self.size / self.N
        self.whole_len = self.segment_len * (self.edges - 1)
        self.side_real_size = self.segment_len * (self.N - 1)   # very close to the requested size

        # a fillet can use at most half a segment from each side (two turns can share one segment)
        self.corner_radius = min(max(self.corner_radius, 0.0), self.segment_len / 2)
        pts = self._points()
        self.corners = sum(1 for i in range(1, len(pts) - 1)
                           if (pts[i][0] - pts[i-1][0], pts[i][1] - pts[i-1][1]) !=
                              (pts[i+1][0] - pts[i][0], pts[i+1][1] - pts[i][1]))
        # each fillet replaces 2r of straight trace with a quarter circle of length pi*r/2
        self.whole_len -= self.corners * self.corner_radius * (2 - math.pi / 2)

    # ---- board items --------------------------------------------------------------

    def _track(self, track):
        track.width = from_mm(self.trace_width)
        track.layer = BL_F_Cu
        if self.net is not None:
            track.net = self.net
        return track

    def _segment(self, p_start, p_end):
        if abs(p_start[0] - p_end[0]) + abs(p_start[1] - p_end[1]) < 1e-9:
            return None   # zero length (two fillets meeting exactly)
        t = Track()
        t.start = _pt(p_start)
        t.end = _pt(p_end)
        return self._track(t)

    def _arc(self, p_start, p_mid, p_end):
        a = ArcTrack()
        a.start = _pt(p_start)
        a.mid = _pt(p_mid)
        a.end = _pt(p_end)
        return self._track(a)

    def _frame_line(self, p_start, p_end, margin):
        s = BoardSegment()
        s.start = _pt((p_start[0] - margin, p_start[1] - margin))
        s.end = _pt((p_end[0] - margin, p_end[1] - margin))
        s.layer = BL_Dwgs_User
        s.attributes.stroke.width = from_mm(0.1)
        return s

    def _label(self):
        text = BoardText()
        text.value = self.info()
        text.position = _pt((self.size + 5, 5))
        text.layer = BL_Cmts_User
        text.attributes.horizontal_alignment = HA_LEFT
        text.attributes.vertical_alignment = VA_TOP
        text.attributes.size = Vector2.from_xy_mm(1, 1)
        text.attributes.stroke_width = from_mm(0.15)
        text.attributes.multiline = True
        text.attributes.line_spacing = 1.0   # the API default is 0, which stacks all rows on one line
        return text

    def _items(self):
        items = []
        s, m = self.size, (self.size - self.side_real_size) / 2

        # frame and centre cross on User.Drawings
        for a, b in [([0, 0], [0, s]), ([0, s], [s, s]), ([s, s], [s, 0]), ([s, 0], [0, 0]),
                     ([s/2, 0], [s/2, s]), ([0, s/2], [s, s/2])]:
            items.append(self._frame_line(a, b, m))

        # pattern: straight runs are merged, turns are optionally filleted with arcs
        pts = [(p[0] * self.segment_len, p[1] * self.segment_len) for p in self._points()]
        r = self.corner_radius
        cur = pts[0]
        for i in range(1, len(pts) - 1):
            d_in = ((pts[i][0] - pts[i-1][0]) / self.segment_len, (pts[i][1] - pts[i-1][1]) / self.segment_len)
            d_out = ((pts[i+1][0] - pts[i][0]) / self.segment_len, (pts[i+1][1] - pts[i][1]) / self.segment_len)
            if d_in == d_out:
                continue   # straight through, keep extending the current run
            if r > 0:
                a = (pts[i][0] - d_in[0] * r, pts[i][1] - d_in[1] * r)      # fillet start
                b = (pts[i][0] + d_out[0] * r, pts[i][1] + d_out[1] * r)    # fillet end
                k = r * (1 - 1 / math.sqrt(2))                              # corner -> arc midpoint
                mid = (pts[i][0] + (d_out[0] - d_in[0]) * k, pts[i][1] + (d_out[1] - d_in[1]) * k)
                items.append(self._segment(cur, a))
                items.append(self._arc(a, mid, b))
                cur = b
            else:
                items.append(self._segment(cur, pts[i]))
                cur = pts[i]
        items.append(self._segment(cur, pts[-1]))

        items.append(self._label())
        return [it for it in items if it is not None]

    def generate(self):
        """Add the pattern to the board and group it."""
        commit = self.board.begin_commit()
        try:
            created = self.board.create_items(self._items())
        except Exception:
            self.board.drop_commit(commit)
            raise
        self.board.push_commit(commit, "Hilbert curve pattern")

        # KiCad 10 silently ignores a group whose items are created in the same commit,
        # so the group is made in a second commit, once the items are on the board.
        commit = self.board.begin_commit()
        group = Group()
        group.items = created
        self.board.create_items(group)
        self.board.push_commit(commit, "Group Hilbert curve pattern")

    # ---- report -------------------------------------------------------------------

    @staticmethod
    def min_clearance(voltage):
        # IPC-2221B table 6-1, column B2: external conductors, uncoated, sea level to 3050 m (mm).
        # Worst case is assumed: on a Hilbert curve, physically adjacent runs can be far apart
        # along the path, so up to the full supply voltage can appear across one gap.
        table = [(15, 0.1), (30, 0.1), (50, 0.6), (100, 0.6), (150, 0.6),
                 (170, 1.25), (250, 1.25), (300, 1.25), (500, 2.5)]
        for v_max, clearance in table:
            if voltage <= v_max:
                return clearance
        return 2.5 + (voltage - 500) * 0.005

    def info(self):
        # https://www.omnicalculator.com/other/pcb-trace-resistance
        resistance = (1.7e-5 * self.whole_len / (self.trace_thickness * self.trace_width)) * (1 + 3.9e-3 * (self.T_trace - 25))
        current = self.voltage / resistance   # use unrounded values; round only for display
        wattage = self.voltage * current
        gap = self.segment_len - self.trace_width   # copper-to-copper spacing between adjacent runs

        text = ('corner r: '    + str(round(self.corner_radius, 5)) + ' mm (' + str(self.corners) + ' turns)\n' +
                'segment len: ' + str(round(self.segment_len, 5)) + ' mm\n' +
                'whole len: '   + str(round(self.whole_len, 5))   + ' mm\n' +
                'gap: '         + str(round(gap, 5))              + ' mm\n' +
                'resistance: '  + str(round(resistance, 5))       + ' ohm\n' +
                'current: '     + str(round(current, 5))          + ' A\n'  +
                'power: '       + str(round(wattage, 5))          + ' W')
        if gap <= 0:
            text += '\nWARNING: traces overlap!'
        elif gap < self.min_clearance(self.voltage):
            text += '\nWARNING: gap < ' + str(self.min_clearance(self.voltage)) + ' mm (IPC-2221)'
        return text
