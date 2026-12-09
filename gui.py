import math
import wx
import pcbnew

from . import hilbert

# https://kicad.mmccoo.com/2017/02/15/adding-gui-elements-in-pcbnew/

def msg( label, msg ):
    msg = wx.MessageDialog(None, msg, label, wx.OK | wx.ICON_WARNING)
    msg.ShowModal()


class SimpleGui(wx.Dialog):
    def __init__(self, parent, board):
        wx.Dialog.__init__(self, parent, title="hilbert gen test", size = (220, 400))
        self.panel = wx.Panel(self)

        # msg("Info", pcbnew.GetWizardsBackTrace() )

        self.board = board
        self.pattern = hilbert.hilbert(self.board)

        # msg("Info", str(self.board) )

        # inputs menu
        self.ord_label = wx.StaticText(self.panel, label = "order", pos=(10 , 10))
        self.ord_textbox = wx.TextCtrl(self.panel, value = "2"    , pos=(120, 10), size = (50, 20))

        self.width_label = wx.StaticText(self.panel, label = "width(mm)", pos=(10 , 30))
        self.width_textbox = wx.TextCtrl(self.panel, value = "0.2"      , pos=(120, 30), size = (50, 20))

        self.t_amb_label = wx.StaticText(self.panel, label = "trace T(C)", pos=(10 , 50))
        self.t_amb_textbox = wx.TextCtrl(self.panel, value = "25.0"    , pos=(120, 50), size = (50, 20))

        self.square_size_label = wx.StaticText(self.panel, label = "square sz", pos=(10 , 70))
        self.square_size_textbox = wx.TextCtrl(self.panel, value = "100"      , pos=(120, 70), size = (50, 20))

        self.track_thickness_label = wx.StaticText(self.panel, label = "thickness(oz)", pos=(10 , 90))
        self.track_thickness_textbox = wx.TextCtrl(self.panel, value = "1"            , pos=(120, 90), size = (50, 20))

        self.working_voltage_label = wx.StaticText(self.panel, label = "working voltage", pos=(10 , 110))
        self.working_voltage_textbox = wx.TextCtrl(self.panel, value = "12"             , pos=(120, 110), size = (50, 20))

        self.corner_label = wx.StaticText(self.panel, label = "corner r(mm)", pos=(10 , 130))
        self.corner_textbox = wx.TextCtrl(self.panel, value = "0"          , pos=(120, 130), size = (50, 20))

        # hover descriptions
        tips = {
            self.ord_textbox: "Hilbert curve order, a whole number 1-8.\nThe pattern is a 2^order x 2^order grid; each step up\nroughly doubles the trace length and quadruples the segment count.",
            self.width_textbox: "Trace width in mm (0.01-10).\nMust be smaller than the segment length, or adjacent runs merge.",
            self.t_amb_textbox: "Expected trace (operating) temperature in C (0-500).\nCopper resistance rises ~0.39 %/C above 25 C,\nso use the heater's working temperature, not the room temperature.",
            self.square_size_textbox: "Side length of the square heater area in mm (1-1000).\nThe outer frame drawn on User.Drawings has this size.",
            self.track_thickness_textbox: "Copper weight in oz/ft^2 (0.25-4), e.g. 0.5, 1, 2.\n1 oz is about 0.035 mm thick.",
            self.working_voltage_textbox: "Supply voltage across the heater in V (0.1-500).\nUsed for current/power and for the IPC-2221 minimum spacing check.",
        }
        tips[self.corner_textbox] = ("Corner (fillet) radius of the trace centreline in mm; 0 = sharp corners.\n"
                                     "Max is half the segment length (larger values are reduced to it).\n"
                                     "Use at least width/2 so the inner edge is rounded too.\n"
                                     "Rounded corners shorten the trace slightly; the length and resistance account for it.")
        for ctrl, tip in tips.items():
            ctrl.SetToolTip(tip)
        self.corner_tip = tips[self.corner_textbox]

        # live corner radius limit: clamp while typing in the radius box (a partly typed number is
        # never larger than the final one), and re-check when leaving the order / size boxes
        # (clamping on every keystroke there would squash the radius while e.g. "100" is typed)
        self.corner_textbox.Bind( wx.EVT_TEXT, self.clamp_corner )
        self.ord_textbox.Bind( wx.EVT_TEXT, self.clamp_order )   # order is one digit, so it is safe to clamp live
        self.last_order = self.ord_textbox.GetValue()
        self.square_size_textbox.Bind( wx.EVT_KILL_FOCUS, self.clamp_corner )
        self.clamp_corner( None )

        # drop down
        net = self.board.GetNetsByName()
        self.netList = []
        for n in net.items():
            self.netList.append(str(n[0]))

        self.netList_label = wx.StaticText(self.panel, label = "net name", pos=(10 , 150))        
        self.netsList = wx.ComboBox( self.panel, pos=(120, 150), size = (75, 25), choices=self.netList )
        self.netsList.Bind( wx.EVT_COMBOBOX, self.OnCombo ) 


        # buttons
        self.calc_button = wx.Button(self.panel, label="Calculate", pos=(10 , 340), size = (80, 20))
        self.gen_button  = wx.Button(self.panel, label="Generate" , pos=(100, 340), size = (80, 20))

        self.calc_button.Bind( wx.EVT_BUTTON, self.calculate )
        self.gen_button.Bind( wx.EVT_BUTTON, self.gener )

        # todo add functionality to assign net to the pattern
        # self.net = NETINFO_ITEM(self.board, "net_name") # https://forum.kicad.info/t/creating-a-net-in-python/2261/16

        # binds
        # self.ord_textbox.Bind( wx.EVT_TEXT, self.calculate )
        # self.width_textbox.Bind( wx.EVT_TEXT, self.calculate )
        # self.t_amb_textbox.Bind( wx.EVT_TEXT, self.calculate )
        # self.square_size_textbox.Bind( wx.EVT_TEXT, self.calculate )
        # self.track_thickness_textbox.Bind( wx.EVT_TEXT, self.calculate )
        # self.working_voltage_textbox.Bind( wx.EVT_TEXT, self.calculate )

        self.result = wx.StaticText(self.panel, label = self.pattern.info(), pos=(10, 180))        


    def _clamp( self, v, min, max ):
        if v < min:
            msg("Wrong value", "min: "+ str( min ) + ", max: " + str( max ) )
            return min
        elif v > max:
            msg("Wrong value", "min: "+ str( min ) + ", max: " + str( max ) )
            return max
        else:
            return v

    def corner_max( self ):
        # largest usable fillet radius: half a segment; None if order/size are not valid numbers yet
        try:
            order = min(max(int(self.ord_textbox.GetValue()), 1), 8)
            size  = min(max(float(self.square_size_textbox.GetValue()), 1), 1000)
        except ValueError:
            return None
        return math.floor(size / 2**order / 2 * 1e4) / 1e4   # round down so the shown value never exceeds it


    def clamp_corner( self, event ):
        if event is not None:
            event.Skip()   # keep default handling (focus change etc.)
        r_max = self.corner_max()
        if r_max is None:
            return
        self.corner_textbox.SetToolTip( self.corner_tip + "\nCurrent max: " + str(r_max) + " mm" )
        try:
            r = float(self.corner_textbox.GetValue())
        except ValueError:
            return   # empty or half-typed ("", "-", "."), leave it alone
        if r > r_max:
            self.corner_textbox.ChangeValue( str(r_max) )   # ChangeValue does not fire EVT_TEXT again
            self.corner_textbox.SetInsertionPointEnd()
        elif r < 0:
            self.corner_textbox.ChangeValue( "0" )
            self.corner_textbox.SetInsertionPointEnd()


    def clamp_order( self, event ):
        # keep the order box a whole number 1..8 while typing, then refresh the corner radius limit
        txt = self.ord_textbox.GetValue().strip()
        if txt == "":
            return   # box being cleared before typing a new digit
        try:
            v = int(txt)
        except ValueError:
            v = None
        if v is None:
            new = self.last_order          # not a whole number (letter, ".", "-"): undo the keystroke
        else:
            new = str(min(max(v, 1), 8))
        if new != txt:
            self.ord_textbox.ChangeValue( new )   # ChangeValue does not fire EVT_TEXT again
            self.ord_textbox.SetInsertionPointEnd()
        self.last_order = new
        self.clamp_corner( None )


    def OnCombo( self, event ):
        # msg( "comb", str( self.netList.index(self.netsList.GetValue()) ) )
        self.pattern.netIndex           = int( self.netList.index(self.netsList.GetValue()) )   # get index of selected net


    def calculate( self, event ):
        try:
            self.pattern.order              = int(self.ord_textbox.GetValue())
            self.pattern.trace_width        = float(self.width_textbox.GetValue())
            self.pattern.trace_thickness_oz = float(self.track_thickness_textbox.GetValue())
            self.pattern.T_trace            = float(self.t_amb_textbox.GetValue())
            self.pattern.size               = float(self.square_size_textbox.GetValue())
            self.pattern.voltage            = float(self.working_voltage_textbox.GetValue())
            self.pattern.corner_radius      = float(self.corner_textbox.GetValue())
        except ValueError as e:
            msg("Wrong value", "Please enter numbers only (order must be a whole number).\n" + str(e))
            return False

        # msg("Info", self.pattern.info() )
        self.pattern.order              = self._clamp( self.pattern.order             , 1   , 8    )
        self.pattern.trace_width        = self._clamp( self.pattern.trace_width       , 0.01, 10   )
        self.pattern.trace_thickness_oz = self._clamp( self.pattern.trace_thickness_oz, 0.25, 4    )
        self.pattern.T_trace            = self._clamp( self.pattern.T_trace           , 0   , 500  )
        self.pattern.size               = self._clamp( self.pattern.size              , 1   , 1000 )
        self.pattern.voltage            = self._clamp( self.pattern.voltage           , 0.1 , 500  )
        self.pattern.corner_radius      = self._clamp( self.pattern.corner_radius     , 0   , 500  )

        self.pattern.calculate()

        self.result.Destroy()
        self.result = wx.StaticText(self.panel, label = self.pattern.info(), pos=(10, 180))
        return True


    def gener( self, event ):
        if not self.calculate( None ):   # make sure the current field values are used
            return
        self.pattern.gen()
        self.pattern.putLabel()
        self.EndModal( wx.ID_OK )
        # self.OnQuit(None)
        # self.Destroy()
