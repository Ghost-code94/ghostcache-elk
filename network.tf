resource "aws_vpc" "this" {
  count = local.elk_runtime_enabled ? 1 : 0

  cidr_block           = var.vpc_cidr
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = {
    Name = "${local.stack_name}-vpc"
  }
}

resource "aws_internet_gateway" "this" {
  count  = local.elk_runtime_enabled ? 1 : 0
  vpc_id = aws_vpc.this[0].id

  tags = {
    Name = "${local.stack_name}-igw"
  }
}

resource "aws_subnet" "public" {
  count = local.elk_runtime_enabled ? 2 : 0

  vpc_id                  = aws_vpc.this[0].id
  cidr_block              = var.public_subnet_cidrs[count.index]
  availability_zone       = data.aws_availability_zones.available.names[count.index]
  map_public_ip_on_launch = true

  tags = {
    Name = "${local.stack_name}-public-${count.index + 1}"
    Tier = "public"
  }
}

resource "aws_subnet" "private" {
  count = local.elk_runtime_enabled ? 2 : 0

  vpc_id                  = aws_vpc.this[0].id
  cidr_block              = var.private_subnet_cidrs[count.index]
  availability_zone       = data.aws_availability_zones.available.names[count.index]
  map_public_ip_on_launch = false

  tags = {
    Name = "${local.stack_name}-private-${count.index + 1}"
    Tier = "private"
  }
}

resource "aws_route_table" "public" {
  count  = local.elk_runtime_enabled ? 1 : 0
  vpc_id = aws_vpc.this[0].id

  route {
    cidr_block = "0.0.0.0/0"
    gateway_id = aws_internet_gateway.this[0].id
  }

  tags = {
    Name = "${local.stack_name}-public"
  }
}

resource "aws_route_table_association" "public" {
  count = local.elk_runtime_enabled ? 2 : 0

  subnet_id      = aws_subnet.public[count.index].id
  route_table_id = aws_route_table.public[0].id
}

resource "aws_eip" "nat" {
  count  = local.elk_runtime_enabled ? 1 : 0
  domain = "vpc"

  tags = {
    Name = "${local.stack_name}-nat"
  }

  depends_on = [aws_internet_gateway.this]
}

resource "aws_nat_gateway" "this" {
  count         = local.elk_runtime_enabled ? 1 : 0
  allocation_id = aws_eip.nat[0].id
  subnet_id     = aws_subnet.public[0].id

  tags = {
    Name = "${local.stack_name}-nat"
  }

  depends_on = [aws_route_table_association.public]
}

resource "aws_route_table" "private" {
  count  = local.elk_runtime_enabled ? 1 : 0
  vpc_id = aws_vpc.this[0].id

  route {
    cidr_block     = "0.0.0.0/0"
    nat_gateway_id = aws_nat_gateway.this[0].id
  }

  tags = {
    Name = "${local.stack_name}-private"
  }
}

resource "aws_route_table_association" "private" {
  count = local.elk_runtime_enabled ? 2 : 0

  subnet_id      = aws_subnet.private[count.index].id
  route_table_id = aws_route_table.private[0].id
}
