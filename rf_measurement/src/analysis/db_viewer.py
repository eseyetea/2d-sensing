"""
Simple GUI for browsing the runs in a QCoDeS database.

From a notebook (the cell stays busy until you close the window):
    from analysis.db_viewer import open_db_viewer
    open_db_viewer('/Users/emmalickey/Documents/2d_sensing/2d_sensing.db')

From a terminal:
    python -m analysis.db_viewer /Users/emmalickey/Documents/2d_sensing/2d_sensing.db

Click a run in the list on the left to see:
    Plot     - the data, plotted with qcodes' plot_dataset
    Info     - experiment, sample, timestamps, parameters, metadata
    Snapshot - the full instrument snapshot saved with the run
Press "Load / refresh" to pick up new runs while a measurement is going.
The viewer only reads from the database.
"""
import json
import os
import sqlite3
import sys
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, ttk

import qcodes as qc
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
from matplotlib.figure import Figure
from qcodes.dataset import load_by_id, plot_dataset
from qcodes.dataset.sqlite.database import connect


class DBViewer:

    def __init__(self, root, db_path):
        self.root = root
        self.conn = None  # qcodes connection to the database, used to load datasets
        root.title('QCoDeS database viewer')
        root.geometry('1400x800')
        root.protocol('WM_DELETE_WINDOW', self.close)

        # --- top bar: database path ---
        top = ttk.Frame(root, padding=5)
        top.pack(side='top', fill='x')
        ttk.Label(top, text='Database:').pack(side='left')
        self.path_var = tk.StringVar(value=db_path)
        ttk.Entry(top, textvariable=self.path_var).pack(side='left', fill='x', expand=True, padx=5)
        ttk.Button(top, text='Browse...', command=self.browse).pack(side='left')
        ttk.Button(top, text='Load / refresh', command=self.load_runs).pack(side='left', padx=5)

        # --- bottom bar: status messages ---
        self.status = tk.StringVar()
        ttk.Label(root, textvariable=self.status, anchor='w', padding=3).pack(side='bottom', fill='x')

        # --- middle: run list (left) and tabs (right) ---
        panes = ttk.PanedWindow(root, orient='horizontal')
        panes.pack(side='top', fill='both', expand=True)

        left = ttk.Frame(panes)
        columns = ['ID', 'Experiment', 'Sample', 'Name', 'Started', 'Done']
        widths = [40, 110, 110, 150, 130, 40]
        self.tree = ttk.Treeview(left, columns=columns, show='headings', selectmode='browse')
        for col, width in zip(columns, widths):
            self.tree.heading(col, text=col)
            self.tree.column(col, width=width, anchor='w')
        tree_scroll = ttk.Scrollbar(left, orient='vertical', command=self.tree.yview)
        self.tree.configure(yscrollcommand=tree_scroll.set)
        tree_scroll.pack(side='right', fill='y')
        self.tree.pack(side='left', fill='both', expand=True)
        self.tree.bind('<<TreeviewSelect>>', self.on_select)
        panes.add(left, weight=1)

        tabs = ttk.Notebook(panes)
        plot_tab = ttk.Frame(tabs)
        self.fig = Figure(figsize=(7, 6), layout='constrained')
        self.canvas = FigureCanvasTkAgg(self.fig, master=plot_tab)
        NavigationToolbar2Tk(self.canvas, plot_tab)  # zoom / pan / save buttons
        self.canvas.get_tk_widget().pack(fill='both', expand=True)
        tabs.add(plot_tab, text='Plot')
        self.info_text = self.make_text_tab(tabs, 'Info')
        self.snapshot_text = self.make_text_tab(tabs, 'Snapshot')
        panes.add(tabs, weight=3)

        self.load_runs()

    def make_text_tab(self, tabs, title):
        """Add a tab with a scrollable, read-only text box and return the text box."""
        frame = ttk.Frame(tabs)
        text = tk.Text(frame, wrap='none', font='TkFixedFont', state='disabled')
        yscroll = ttk.Scrollbar(frame, orient='vertical', command=text.yview)
        xscroll = ttk.Scrollbar(frame, orient='horizontal', command=text.xview)
        text.configure(yscrollcommand=yscroll.set, xscrollcommand=xscroll.set)
        yscroll.pack(side='right', fill='y')
        xscroll.pack(side='bottom', fill='x')
        text.pack(fill='both', expand=True)
        tabs.add(frame, text=title)
        return text

    def set_text(self, text_widget, content):
        text_widget.configure(state='normal')
        text_widget.delete('1.0', 'end')
        text_widget.insert('1.0', content)
        text_widget.configure(state='disabled')

    def browse(self):
        path = filedialog.askopenfilename(title='Choose a QCoDeS database',
                                          filetypes=[('QCoDeS database', '*.db'), ('All files', '*')])
        if path:
            self.path_var.set(path)
            self.load_runs()

    def load_runs(self):
        """Fill the run list from the database (newest run first)."""
        path = self.path_var.get()
        if not os.path.isfile(path):
            self.status.set(f'File not found: {path}')
            return

        # read the run list directly with sqlite, opened read-only
        query = """
            SELECT runs.run_id, runs.captured_run_id, experiments.name, experiments.sample_name,
                   runs.name, runs.run_timestamp, runs.is_completed
            FROM runs JOIN experiments ON runs.exp_id = experiments.exp_id
            ORDER BY runs.run_id DESC
        """
        con = sqlite3.connect(Path(path).resolve().as_uri() + '?mode=ro', uri=True)
        rows = con.execute(query).fetchall()
        con.close()

        # qcodes connection, used to load the full dataset when a run is clicked
        if self.conn is not None:
            self.conn.close()
        self.conn = connect(path)

        self.tree.delete(*self.tree.get_children())
        for run_id, captured_id, exp_name, sample, name, start, done in rows:
            started = datetime.fromtimestamp(start).strftime('%Y-%m-%d %H:%M') if start else ''
            self.tree.insert('', 'end', iid=str(run_id),
                             values=[captured_id, exp_name, sample, name, started, 'yes' if done else 'no'])
        self.status.set(f'{len(rows)} runs in {path}')

    def on_select(self, event=None):
        selection = self.tree.selection()
        if not selection:
            return
        run_id = int(selection[0])
        self.status.set(f'Loading run {run_id}...')
        self.root.update_idletasks()
        try:
            ds = load_by_id(run_id, conn=self.conn)
        except Exception as e:
            self.status.set(f'Could not load run {run_id}: {e}')
            return
        self.show_info(ds)
        self.show_snapshot(ds)
        self.show_plot(ds)
        self.status.set(f'Run {ds.captured_run_id}: {ds.name}  ({ds.number_of_results} rows saved)')

    def show_info(self, ds):
        lines = [
            f'Run ID:       {ds.captured_run_id}',
            f'Experiment:   {ds.exp_name}',
            f'Sample:       {ds.sample_name}',
            f'Name:         {ds.name}',
            f'GUID:         {ds.guid}',
            f'Started:      {ds.run_timestamp()}',
            f'Completed:    {ds.completed_timestamp()}',
            f'Rows saved:   {ds.number_of_results}',
            '',
            'Load in a notebook:',
            f'    ds = load_by_run_spec(captured_run_id={ds.captured_run_id})',
            '',
            'Measured parameters:',
        ]
        for dependent, setpoints in ds.description.interdeps.dependencies.items():
            setpoint_names = ', '.join(f'{s.name} [{s.unit}]' for s in setpoints)
            lines.append(f'    {dependent.name} [{dependent.unit}]   vs   {setpoint_names}')

        lines += ['', 'Metadata:']
        if ds.metadata:
            for key, value in ds.metadata.items():
                lines.append(f'    {key}: {value}')
        else:
            lines.append('    (none)')
        self.set_text(self.info_text, '\n'.join(lines))

    def show_snapshot(self, ds):
        if ds.snapshot:
            self.set_text(self.snapshot_text, json.dumps(ds.snapshot, indent=2))
        else:
            self.set_text(self.snapshot_text, 'No snapshot saved with this run.')

    def show_plot(self, ds):
        self.fig.clear()
        n_plots = len(ds.description.interdeps.dependencies)
        if n_plots == 0 or ds.number_of_results == 0:
            self.fig.text(0.5, 0.5, 'No data to plot', ha='center')
        else:
            axes = self.fig.subplots(n_plots, 1, squeeze=False)[:, 0]
            try:
                plot_dataset(ds, axes=list(axes))
            except Exception as e:
                self.fig.clear()
                self.fig.text(0.5, 0.5, f'Could not plot this run:\n{e}', ha='center', wrap=True)
        self.canvas.draw()

    def close(self):
        if self.conn is not None:
            self.conn.close()
        self.root.destroy()


def open_db_viewer(db_path=None):
    """Open the viewer. If no path is given, use the database qcodes is currently set to."""
    if db_path is None:
        db_path = qc.config.core.db_location
    root = tk.Tk()
    DBViewer(root, str(db_path))
    root.mainloop()


if __name__ == '__main__':
    open_db_viewer(sys.argv[1] if len(sys.argv) > 1 else None)
