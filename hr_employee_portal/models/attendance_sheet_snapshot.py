import calendar

MONTHS = 'January February March April May June July August September October November December'.split()
CODES = set('P R H S C U D OT LR'.split()) | {''}
LEGEND = 'R H S C U D OT'.split()

def require(ok, message):
    if not ok:
        raise ValueError(message)

def cell(grid, r, c):
    return grid[r][c] if r < len(grid) and c < len(grid[r]) else ''

def segment(grid, r, c, n):
    return [cell(grid, r, j) for j in range(c, c+n)]

def _prepare_existing_capacity(grid, month, attendance_rows, gid):
    require(segment(grid, 0, 1, 31) == list(range(1, 32)), 'Unexpected day-number header.')
    require(cell(grid, 2, 0) in MONTHS, 'Expected a month name in A3.')
    require(all(isinstance(x, str) and x.startswith('=') for x in segment(grid, 1, 1, 31)), 'Weekday formulas not found.')
    legends = [i for i in range(4, len(grid)) if cell(grid, i, 0) == '' and segment(grid, i, 3, 7) == LEGEND]
    require(len(legends) == 1, 'Expected exactly one attendance legend.')
    end = legends[0]
    capacity = end - 3
    require(0 < len(attendance_rows) <= capacity, 'Employee count is zero or exceeds the safe template capacity.')
    existing = {}
    for i in range(3, end):
        name = cell(grid, i, 0)
        require(isinstance(name, str) and not name.startswith('='), 'Unexpected employee-name cell.')
        require(all(isinstance(x, str) and x in CODES for x in segment(grid, i, 1, 31)), 'Unexpected value in attendance area.')
        key = name.strip().casefold()
        if key:
            require(key not in existing, 'Duplicate employee name in the sheet.')
            existing[key] = i-3
    latest = {}
    days = calendar.monthrange(month.year, month.month)[1]
    for row in attendance_rows:
        name = row['employee_name'].strip()
        key = name.casefold()
        codes = list(row['day_codes'])
        require(bool(name) and key not in latest and not name.startswith('='), 'Blank, duplicate or invalid Odoo employee name.')
        require(len(codes) == 31 and all(isinstance(x, str) and x in CODES for x in codes) and not any(codes[days:]), 'Invalid Odoo attendance row.')
        latest[key] = [name] + codes
    table = [['']*32 for _ in range(capacity)]
    unplaced = []
    for key, row in latest.items():
        if key in existing:
            table[existing[key]] = row
        else:
            unplaced.append(row)
    slots = [i for i, row in enumerate(table) if not row[0]]
    for i, row in zip(slots, unplaced):
        table[i] = row
    weekdays = [f'=TEXT(DATE({month.year},{month.month},{d}),"ddd")' if d <= days else '=""' for d in range(1,32)]
    ranges = [(2, 0, [[MONTHS[month.month-1]]], False), (1, 1, [weekdays], True), (3, 0, table, False)]
    requests = []
    for r, c, matrix, formula in ranges:
        kind = 'formulaValue' if formula else 'stringValue'
        requests.append({'updateCells': {'range': {'sheetId': int(gid), 'startRowIndex': r, 'endRowIndex': r+len(matrix), 'startColumnIndex': c, 'endColumnIndex': c+len(matrix[0])}, 'fields': 'userEnteredValue', 'rows': [{'values': [{'userEnteredValue': {kind: x}} if x else {} for x in row]} for row in matrix]}})
    protected = [segment(grid, i, 32, 9) for i in range(3, end+1)]
    return {'requests': requests, 'ranges': ranges, 'count': len(latest), 'end': end, 'protected': protected, 'legend': segment(grid, end, 0, 32)}

def verify_refresh(grid, plan):
    for r, c, matrix, formula in plan['ranges']:
        for i, expected in enumerate(matrix, r):
            require(segment(grid, i, c, len(expected)) == expected, 'Sheet refresh readback does not match the Odoo snapshot.')
    # Google may preserve trailing line breaks when applying cell formatting.
    normalize=lambda v:v.rstrip(chr(13)+chr(10)) if isinstance(v,str) and v.startswith('=') else v
    actual=[segment(grid,i,32,9) for i in range(3,plan['end']+1)]
    require([[normalize(v) for v in row] for row in actual]==[[normalize(v) for v in row] for row in plan['protected']], 'Unexpected change to totals cells.')
    require(segment(grid, plan['end'], 0, 32) == plan['legend'], 'Unexpected change to attendance legend.')


def standard_total_formulas(n):
    ref=f'$B{n}:$AF{n}'
    count=lambda code:f'=COUNTIF({ref},"{code}")'
    return [f'=AH{n}+AI{n}+AJ{n}+AK{n}+AL{n}+AN{n}',count('P'),count('R'),count('H')+' + '+count('OT')[1:],count('S'),count('C'),count('U'),count('D'),count('OT')]


def prepare_refresh(grid, month, attendance_rows, gid):
    legends=[i for i in range(4,len(grid)) if cell(grid,i,0)=='' and segment(grid,i,3,7)==LEGEND]
    require(len(legends)==1,'Expected exactly one attendance legend.')
    end=legends[0]
    capacity=end-3
    extra=max(0,len(attendance_rows)-capacity)
    if not extra:
        plan=_prepare_existing_capacity(grid,month,attendance_rows,gid)
        plan['expanded_by']=0
        return plan
    require(end+extra in range(4,1000),'Attendance template exceeds the supported range.')
    require([str(x).strip() for x in segment(grid,end-1,32,9)]==standard_total_formulas(end),'Cannot safely extend an unrecognized totals formula layout.')
    totals=[standard_total_formulas(n) for n in range(end+1,end+extra+1)]
    expanded=grid[:end]+[['']*32+row for row in totals]+grid[end:]
    plan=_prepare_existing_capacity(expanded,month,attendance_rows,gid)
    def area(r1,r2,c1,c2):
        return {'sheetId':int(gid),'startRowIndex':r1,'endRowIndex':r2,'startColumnIndex':c1,'endColumnIndex':c2}
    requests=[{'insertDimension':{'range':{'sheetId':int(gid),'dimension':'ROWS','startIndex':end,'endIndex':end+extra},'inheritFromBefore':True}}]
    for paste in ('PASTE_FORMAT','PASTE_DATA_VALIDATION'):
        requests.append({'copyPaste':{'source':area(end-1,end,0,41),'destination':area(end,end+extra,0,41),'pasteType':paste,'pasteOrientation':'NORMAL'}})
    requests.append({'updateCells':{'range':area(end,end+extra,32,41),'fields':'userEnteredValue','rows':[{'values':[{'userEnteredValue':{'formulaValue':v}} for v in row]} for row in totals]}})
    plan['requests']=requests+plan['requests']
    plan['expanded_by']=extra
    return plan
