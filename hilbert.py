# https://www.programcreek.com/python/example/116915/pcbnew.GetBoard

import math
import wx
import pcbnew
from pcbnew import NETINFO_ITEM


class hilbert(object):
    """docstring for hilbert"""
    order = 2
    trace_width = 0.2
    trace_thickness_oz = 1
    trace_thickness = trace_thickness_oz * 0.0347
    T_trace = 25    # trace operating temperature, C
    size = 100
    voltage = 12
    netIndex = 0
    corner_radius = 0.0   # mm, 0 = sharp corners
    corners = 0           # number of 90 degree turns in the curve

    N = 2**order
    edges = N*N

    segment_len = size / N
    whole_len = segment_len * (edges-1)

    side_real_size = segment_len * (N-1) # square size will be very close to the set one self.size


    def __init__(self, board):
        self.board = board
        self.group = None
        self.netList = self.board.GetNetsByName()

    def _add_track( self, track ):
        track.SetWidth(int(self.trace_width * 1e6))
        track.SetLayer(pcbnew.F_Cu)
        track.SetNet( list(self.netList.items())[self.netIndex][1] )
        self.board.Add(track)
        self.group.AddItem(track)


    def _draw_arc( self, p_start, p_mid, p_end ):
        arc = pcbnew.PCB_ARC(self.board)
        arc.SetStart( pcbnew.VECTOR2I_MM( float(p_start[0]), float(p_start[1]) ) )
        arc.SetMid  ( pcbnew.VECTOR2I_MM( float(p_mid[0])  , float(p_mid[1])   ) )
        arc.SetEnd  ( pcbnew.VECTOR2I_MM( float(p_end[0])  , float(p_end[1])   ) )
        self._add_track( arc )


    def _draw_segment( self, p_start, p_end ):
        if abs(p_start[0]-p_end[0]) + abs(p_start[1]-p_end[1]) < 1e-9:
            return   # zero length (two fillets meeting exactly)

        track = pcbnew.PCB_TRACK(self.board) # PCB_TRACK FP_SHAPE
        track.SetStart( pcbnew.VECTOR2I_MM( float(p_start[0]), float(p_start[1]) ) )
        track.SetEnd  ( pcbnew.VECTOR2I_MM( float(p_end[0])  , float(p_end[1])   ) )

        # Size here is specified as integer nanometers, so multiply mm by 1e6
        track.SetWidth(int(self.trace_width * 1e6))
        track.SetLayer(pcbnew.F_Cu)

        # net = NETINFO_ITEM(self.board, "/heater")

        # self.board.AppendNet(net)
        # track.SetNetCode(net.GetNet())
        # nets = brd.GetNetsByName()
        # track.SetNetCode(0x7ff0a9a5c900)
        # print("fsdfgsgdfg")

        self._add_track( track )

        # msg("Info", str( len(net.items()) ) )


    def _draw_frame_line( self, p_start, p_end, margin ):
        track = pcbnew.PCB_SHAPE(self.board)
        track.SetStart( pcbnew.VECTOR2I_MM( float(p_start[0]-margin), float(p_start[1]-margin) ) )
        track.SetEnd  ( pcbnew.VECTOR2I_MM( float(  p_end[0]-margin), float(  p_end[1]-margin) ) )

        # Size here is specified as integer nanometers, so multiply mm by 1e6
        track.SetWidth(int(0.1 * 1e6))
        track.SetLayer(pcbnew.Dwgs_User)
        self.board.Add(track)
        self.group.AddItem(track)


    def _pattern( self, p ):
        pattern = [ [0, 0],
                    [0, 1],
                    [1, 1],
                    [1, 0] ]

        index = p & 0b0011
        ptr = pattern[index]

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
                ptr[0]+=_len
        return ptr


    def _points(self):
        # Hilbert curve vertices in grid units
        return [ self._pattern(i) for i in range(self.edges) ]


    def calculate(self):
        self.trace_thickness = self.trace_thickness_oz * 0.0347
        self.N = 2 ** self.order
        self.edges = self.N * self.N

        self.segment_len = self.size / self.N
        self.whole_len = self.segment_len * (self.edges-1)
        self.side_real_size = self.segment_len * (self.N-1)

        # a fillet can use at most half a segment from each side (two turns can share one segment)
        self.corner_radius = min(max(self.corner_radius, 0.0), self.segment_len / 2)
        pts = self._points()
        self.corners = sum(1 for i in range(1, len(pts)-1)
                           if (pts[i][0]-pts[i-1][0], pts[i][1]-pts[i-1][1]) != (pts[i+1][0]-pts[i][0], pts[i+1][1]-pts[i][1]))
        # each fillet replaces 2r of straight trace with a quarter circle of length pi*r/2
        self.whole_len -= self.corners * self.corner_radius * (2 - math.pi/2)


    def gen(self):
        # from . import gui

        # create the group only when actually generating, so cancelling the dialog leaves the board untouched
        self.group = pcbnew.PCB_GROUP(self.board)
        self.board.Add(self.group)

        fr_margin = (self.size - self.side_real_size) / 2

        # gui.msg("in put label", str(fr_margin) )

        # draw frame
        self._draw_frame_line( [0, 0]                , [0, self.size]        , fr_margin )
        self._draw_frame_line( [0, self.size]        , [self.size, self.size], fr_margin )
        self._draw_frame_line( [self.size, self.size], [self.size, 0]        , fr_margin )
        self._draw_frame_line( [self.size, 0]        , [0, 0]                , fr_margin )
        # draw cross
        self._draw_frame_line( [self.size/2, 0]       , [self.size/2, self.size], fr_margin )
        self._draw_frame_line( [0, self.size/2]       , [self.size, self.size/2], fr_margin )        
        # draw pattern: straight runs are merged, turns are optionally filleted with arcs
        pts = [ (p[0]*self.segment_len, p[1]*self.segment_len) for p in self._points() ]
        r = self.corner_radius
        cur = pts[0]
        for i in range(1, len(pts)-1):
            d_in  = ( (pts[i][0]-pts[i-1][0]) / self.segment_len, (pts[i][1]-pts[i-1][1]) / self.segment_len )
            d_out = ( (pts[i+1][0]-pts[i][0]) / self.segment_len, (pts[i+1][1]-pts[i][1]) / self.segment_len )
            if d_in == d_out:
                continue   # straight through, keep extending the current run
            if r > 0:
                a = ( pts[i][0] - d_in[0]*r , pts[i][1] - d_in[1]*r  )   # fillet start
                b = ( pts[i][0] + d_out[0]*r, pts[i][1] + d_out[1]*r )   # fillet end
                k = r * (1 - 1/math.sqrt(2))                             # corner -> arc midpoint
                m = ( pts[i][0] + (d_out[0]-d_in[0])*k, pts[i][1] + (d_out[1]-d_in[1])*k )
                self._draw_segment( cur, a )
                self._draw_arc( a, m, b )
                cur = b
            else:
                self._draw_segment( cur, pts[i] )
                cur = pts[i]
        self._draw_segment( cur, pts[-1] ) 


    def putLabel(self):
        # from . import gui
        legend = self.info()

        text = pcbnew.PCB_TEXT(self.board)
        text.SetText(legend)
        text.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
        text.SetPosition( pcbnew.VECTOR2I_MM( float(self.size+5), float(5) ) )
        text.SetLayer(pcbnew.Cmts_User)
        # track.SetEnd  ( pcbpoint( (p_end[0]  , p_end[1]  ) ) )
        self.board.Add(text)


    @staticmethod
    def min_clearance(voltage):
        # IPC-2221B table 6-1, column B2: external conductors, uncoated, sea level to 3050 m (mm).
        # Worst case is assumed: on a Hilbert curve, physically adjacent runs can be far apart
        # along the path, so up to the full supply voltage can appear across one gap.
        table = [ (15, 0.1), (30, 0.1), (50, 0.6), (100, 0.6), (150, 0.6),
                  (170, 1.25), (250, 1.25), (300, 1.25), (500, 2.5) ]
        for v_max, clearance in table:
            if voltage <= v_max:
                return clearance
        return 2.5 + (voltage - 500) * 0.005


    def info(self):
        # https://www.omnicalculator.com/other/pcb-trace-resistance
        resistance = (1.7e-5 * self.whole_len / (self.trace_thickness * self.trace_width)) * (1 + 3.9e-3 * (self.T_trace-25))
        current = self.voltage / resistance   # use unrounded values; round only for display
        wattage = self.voltage * current
        gap = self.segment_len - self.trace_width   # copper-to-copper spacing between adjacent runs

        text = ( 'corner r: '    + str(round(self.corner_radius, 5)) + ' mm (' + str(self.corners) + ' turns)\n' +
                 'segment len: ' + str(round(self.segment_len, 5)) + ' mm\n' +
                 'whole len: '   + str(round(self.whole_len, 5))   + ' mm\n' +
                 'gap: '         + str(round(gap, 5))              + ' mm\n' +
                 'resistance: '  + str(round(resistance, 5))       + ' ohm\n' +
                 'current: '     + str(round(current, 5))          + ' A\n'  +
                 'power: '       + str(round(wattage, 5))          + ' W'
               )
        if gap <= 0:
            text += '\nWARNING: traces overlap!'
        elif gap < self.min_clearance(self.voltage):
            text += '\nWARNING: gap < ' + str(self.min_clearance(self.voltage)) + ' mm (IPC-2221)'
        return text
