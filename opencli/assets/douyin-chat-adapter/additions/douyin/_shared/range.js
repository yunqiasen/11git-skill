export const rangeArgs = [
  { name: 'limit', type: 'int', help: '最近N条，未指定其他范围时默认20' },
  { name: 'since', type: 'str', help: '发布时间起点，日期或带时区时间' },
  { name: 'until', type: 'str', help: '发布时间终点，日期包含当天' },
  { name: 'range', type: 'str', help: '按发布时间从新到旧的序号范围，例如2:10' },
  { name: 'ids', type: 'str', help: '逗号分隔的作品ID清单' },
  { name: 'all', type: 'bool', default: false, help: '全部当前可访问作品' },
  { name: 'max-pages', type: 'int', help: '分页安全预算，默认200；达到时明确报告未完成' },
];
